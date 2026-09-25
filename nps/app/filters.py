"""One filter object shared by the analytics page, the intent breakdown and CSV export."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, TypeVar
from urllib.parse import urlencode

from sqlalchemy import Select

from app import models
from app.nps import CATEGORY_RANGES

SORTS = ("score_desc", "score_asc", "newest", "oldest")
GROUPS = ("none", "intent")
DAY_PRESETS = (7, 30, 90)

S = TypeVar("S", bound=Select)  # type: ignore[type-arg]


def _int(value: str | None, allowed: range | tuple[int, ...]) -> int | None:
    try:
        number = int(value) if value not in (None, "") else None
    except ValueError:
        return None
    return number if number is not None and number in allowed else None


def _date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


def _choice(value: str | None, allowed: tuple[str, ...], default: str) -> str:
    return value if value in allowed else default


def _start_of(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


@dataclass(frozen=True)
class ResponseFilter:
    customer: str | None = None
    survey: str | None = None
    intent: str | None = None
    score: int | None = None
    score_min: int | None = None
    score_max: int | None = None
    category: str | None = None
    days: int | None = None
    start: date | None = None
    end: date | None = None
    sort: str = "score_desc"
    group: str = "none"
    demo: bool = True  # include sample rows

    @classmethod
    def from_params(cls, params: Mapping[str, str]) -> "ResponseFilter":
        scores = range(0, 11)
        category = params.get("category")
        return cls(
            customer=params.get("customer") or None,
            survey=params.get("survey") or None,
            intent=params.get("intent") or None,
            score=_int(params.get("score"), scores),
            score_min=_int(params.get("score_min"), scores),
            score_max=_int(params.get("score_max"), scores),
            category=category if category in CATEGORY_RANGES else None,
            days=_int(params.get("days"), DAY_PRESETS),
            start=_date(params.get("start")),
            end=_date(params.get("end")),
            sort=_choice(params.get("sort"), SORTS, "score_desc"),
            group=_choice(params.get("group"), GROUPS, "none"),
            demo=params.get("demo") not in ("0", "false", "False"),
        )

    def query_items(self) -> list[tuple[str, str]]:
        defaults = asdict(ResponseFilter())
        items = []
        for key, value in asdict(self).items():
            if value is None or value == defaults[key]:
                continue
            items.append((key, value.isoformat() if isinstance(value, date) else str(value)))
        return items

    def to_query(self, **changes: Any) -> str:
        return urlencode(replace(self, **changes).query_items())

    def apply(self, stmt: S, *, now: datetime | None = None, include_intent: bool = True) -> S:
        r = models.Response
        now = now or datetime.now(UTC)
        if self.customer:
            stmt = stmt.where(r.customer_id == self.customer)
        if self.survey:
            stmt = stmt.where(r.survey_id == self.survey)
        if self.intent and include_intent:
            stmt = stmt.where(r.intent == self.intent)
        if self.score is not None:
            stmt = stmt.where(r.score == self.score)
        if self.score_min is not None:
            stmt = stmt.where(r.score >= self.score_min)
        if self.score_max is not None:
            stmt = stmt.where(r.score <= self.score_max)
        if self.category:
            low, high = CATEGORY_RANGES[self.category]  # type: ignore[index]
            stmt = stmt.where(r.score >= low, r.score <= high)
        if self.days:
            stmt = stmt.where(r.created_at >= now - timedelta(days=self.days))
        if self.start:
            stmt = stmt.where(r.created_at >= _start_of(self.start))
        if self.end:
            stmt = stmt.where(r.created_at < _start_of(self.end + timedelta(days=1)))
        if not self.demo:
            stmt = stmt.where(r.is_demo.is_(False))
        return stmt
