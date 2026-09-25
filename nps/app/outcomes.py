"""Human-readable views of Beacon's search outcomes (intents + response metadata)."""

from collections.abc import Mapping
from typing import Any

from app.nps import Summary

LABELS = {
    "search_with_contacts": "Got contacts",
    "search_no_contacts": "Results, no contacts",
    "search_no_results": "No results",
    "live_audience": "Live audience",
}
QUERY_PREVIEW = 90
MIN_HEADLINE_RESPONSES = 3


ACRONYMS = {"ai", "hvac", "it", "mep", "saas"}
MARKET_OVERRIDES = {"aerospace_defense": "Aerospace & defense"}


def humanize(value: str) -> str:
    """Readable market labels: healthcare_it -> Healthcare IT. Already-formatted text is kept."""
    key = value.strip()
    if key.lower() in MARKET_OVERRIDES:
        return MARKET_OVERRIDES[key.lower()]
    if key != key.lower():
        return key  # already has capitals, e.g. "Washington, DC"
    words = [
        w.upper() if w in ACRONYMS else "&" if w == "and" else w
        for w in key.replace("_", " ").split()
    ]
    text = " ".join(words)
    return text[:1].upper() + text[1:]


def label_for(intent: str) -> str:
    return LABELS.get(intent, intent)


def _count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _text(value: Any) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def outcome_line(meta: Mapping[str, Any] | None) -> str:
    """One line such as: 8 results · 2 with contacts · construction · DC · “query…”."""
    if not meta:
        return ""
    parts = []
    results = _count(meta.get("results"))
    if results is not None:
        parts.append(f"{results} result{'' if results == 1 else 's'}")
    with_contacts = _count(meta.get("with_contacts"))
    if with_contacts is not None and results != 0:
        parts.append(f"{with_contacts} with contacts")
    industry = _text(meta.get("industry"))
    if industry:
        parts.append(humanize(industry))
    location = _text(meta.get("location"))
    if location:
        parts.append(location)
    query = _text(meta.get("query"))
    if query:
        preview = query if len(query) <= QUERY_PREVIEW else query[: QUERY_PREVIEW - 1] + "…"
        parts.append(f"“{preview}”")
    return " · ".join(parts)


def contact_headline(stats: Mapping[str, Summary]) -> dict[str, Any] | None:
    """The one-sentence insight: how much getting contacts moves NPS. None if data is too thin."""
    got = stats.get("search_with_contacts")
    missed = stats.get("search_no_contacts")
    if not got or not missed or got.nps is None or missed.nps is None:
        return None
    if min(got.count, missed.count) < MIN_HEADLINE_RESPONSES:
        return None
    delta = got.nps - missed.nps
    direction = "higher" if delta >= 0 else "lower"
    return {
        "delta": delta,
        "with_contacts": got.nps,
        "without_contacts": missed.nps,
        "text": (
            f"Users who get contacts score {abs(delta)} NPS points {direction} than users who don't"
        ),
        "basis": f"{got.count} vs {missed.count} responses",
    }
