from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app import models
from app.filters import ResponseFilter
from app.nps import Summary, summarize


@dataclass(frozen=True)
class IntentStat:
    intent: str
    summary: Summary


@dataclass(frozen=True)
class IntentGroup:
    intent: str
    summary: Summary
    rows: list[models.Response]


def _order(sort: str) -> tuple:  # type: ignore[type-arg]
    r = models.Response
    return {
        "score_desc": (r.score.desc(), r.created_at.desc()),
        "score_asc": (r.score.asc(), r.created_at.desc()),
        "newest": (r.created_at.desc(),),
        "oldest": (r.created_at.asc(),),
    }[sort]


def filtered_responses(
    db: Session, rf: ResponseFilter, *, now: datetime | None = None, limit: int | None = None
) -> list[models.Response]:
    stmt = select(models.Response).options(
        joinedload(models.Response.customer), joinedload(models.Response.survey)
    )
    stmt = rf.apply(stmt, now=now).order_by(*_order(rf.sort))
    if limit:
        stmt = stmt.limit(limit)
    return list(db.scalars(stmt).all())


def weekly_trend(
    db: Session, rf: ResponseFilter, *, weeks: int = 8, now: datetime | None = None
) -> list[dict[str, Any]]:
    """NPS per 7-day window, oldest first, ending now. Empty weeks have nps None."""
    now = now or datetime.now(UTC)
    start = now - timedelta(weeks=weeks)
    stmt = rf.apply(select(models.Response.created_at, models.Response.score), now=now).where(
        models.Response.created_at >= start
    )
    buckets: list[list[int]] = [[] for _ in range(weeks)]
    for created_at, score in db.execute(stmt):
        created = created_at if created_at.tzinfo else created_at.replace(tzinfo=UTC)
        index = int((created - start) / timedelta(weeks=1))
        if 0 <= index < weeks:
            buckets[index].append(score)
    trend = []
    for i, scores in enumerate(buckets):
        summary = summarize(scores)
        trend.append(
            {
                "week_start": (start + timedelta(weeks=i)).date().isoformat(),
                "week_end": (start + timedelta(weeks=i + 1)).date().isoformat(),
                "count": summary.count,
                "nps": summary.nps,
            }
        )
    return trend


def market_breakdown(
    db: Session,
    rf: ResponseFilter,
    *,
    limit: int = 6,
    min_count: int = 3,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """NPS per market (response meta 'industry', humanized), biggest first."""
    from app.outcomes import humanize  # local import: outcomes imports nps, keep queries light

    stmt = rf.apply(select(models.Response.meta, models.Response.score), now=now)
    by_market: dict[str, list[int]] = defaultdict(list)
    for meta, score in db.execute(stmt):
        industry = meta.get("industry") if isinstance(meta, dict) else None
        if isinstance(industry, str) and industry.strip():
            by_market[humanize(industry)].append(score)
    rows: list[dict[str, Any]] = []
    for label, scores in by_market.items():
        s = summarize(scores)
        if s.count >= min_count:
            rows.append({"label": label, "count": s.count, "nps": s.nps, "average": s.average})
    rows.sort(key=lambda r: (-r["count"], r["label"]))
    return rows[:limit]


def filtered_scores(db: Session, rf: ResponseFilter, *, now: datetime | None = None) -> list[int]:
    return list(db.scalars(rf.apply(select(models.Response.score), now=now)).all())


def intent_breakdown(
    db: Session, rf: ResponseFilter, *, now: datetime | None = None
) -> list[IntentStat]:
    """Per-intent stats under every filter except intent, so all intents stay visible."""
    stmt = rf.apply(
        select(models.Response.intent, models.Response.score), now=now, include_intent=False
    )
    by_intent: dict[str, list[int]] = defaultdict(list)
    for intent, score in db.execute(stmt):
        by_intent[intent].append(score)
    stats = [IntentStat(intent, summarize(values)) for intent, values in by_intent.items()]
    return sorted(stats, key=lambda s: (-s.summary.count, s.intent))


def grouped_by_intent(rows: list[models.Response], sort: str) -> list[IntentGroup]:
    buckets: dict[str, list[models.Response]] = defaultdict(list)
    for row in rows:  # rows are already sorted; buckets keep that order
        buckets[row.intent].append(row)
    groups = [
        IntentGroup(intent, summarize(r.score for r in items), items)
        for intent, items in buckets.items()
    ]
    if sort in ("score_desc", "score_asc"):
        groups.sort(key=lambda g: g.summary.average or 0, reverse=sort == "score_desc")
    else:
        groups.sort(key=lambda g: -g.summary.count)
    return groups
