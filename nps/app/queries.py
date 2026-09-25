from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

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
