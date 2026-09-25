"""Pure NPS math. The only place scores are classified or aggregated."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

Category = Literal["detractor", "passive", "promoter"]
CATEGORIES: tuple[Category, ...] = ("promoter", "passive", "detractor")
CATEGORY_RANGES: dict[Category, tuple[int, int]] = {
    "detractor": (0, 6),
    "passive": (7, 8),
    "promoter": (9, 10),
}


def classify(score: int) -> Category:
    if score >= 9:
        return "promoter"
    if score >= 7:
        return "passive"
    return "detractor"


def _round(value: float, places: int = 0) -> Decimal:
    quantum = Decimal(1).scaleb(-places)
    return Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP)


def _pct(part: int, total: int) -> float:
    return float(_round(part * 100 / total, 1))


@dataclass(frozen=True)
class Summary:
    count: int
    promoters: int
    passives: int
    detractors: int
    promoter_pct: float | None
    passive_pct: float | None
    detractor_pct: float | None
    average: float | None
    nps: int | None


def summarize(scores: Iterable[int]) -> Summary:
    values = list(scores)
    n = len(values)
    promoters = sum(1 for s in values if s >= 9)
    detractors = sum(1 for s in values if s <= 6)
    passives = n - promoters - detractors
    if n == 0:
        return Summary(0, 0, 0, 0, None, None, None, None, None)
    return Summary(
        count=n,
        promoters=promoters,
        passives=passives,
        detractors=detractors,
        promoter_pct=_pct(promoters, n),
        passive_pct=_pct(passives, n),
        detractor_pct=_pct(detractors, n),
        average=float(_round(sum(values) / n, 1)),
        nps=int(_round((promoters - detractors) * 100 / n)),
    )


def distribution(scores: Iterable[int]) -> list[int]:
    counts = [0] * 11
    for s in scores:
        counts[s] += 1
    return counts
