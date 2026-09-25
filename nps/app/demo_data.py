"""Fictional sample responses for the admin demo console (flagged is_demo, removable).

They model Beacon's search outcomes over eight weeks: contact coverage improves over time,
users who get contacts are mostly promoters, and empty searches produce detractors. Every row
is invented; no real people, companies or searches.
"""

import random
import secrets
from datetime import datetime, timedelta
from typing import Any

from app import models

WEEKS = 8
DEFAULT_COUNT = 160
# Fixed so the demo is predictable: NPS climbs from about -48 to +33 week by week.
DEMO_SEED = 263

# (search text, parsed industry, parsed location)
MARKETS = [
    ("MEP subcontractors in Northern Virginia, 50-300 employees", "mep", "Northern Virginia"),
    (
        "Construction management firms in the DMV hiring Assistant Superintendents",
        "construction",
        "Washington, DC",
    ),
    ("Aerospace & defense firms in Huntsville", "aerospace & defense", "Huntsville, AL"),
    ("Civil engineering companies in Atlanta", "civil engineering", "Atlanta, GA"),
    (
        "Healthcare IT companies in Baltimore hiring project managers",
        "healthcare it",
        "Baltimore, MD",
    ),
    ("General contractors in Richmond with 100+ employees", "construction", "Richmond, VA"),
]

# Score weights for 0..10 per outcome.
SCORE_WEIGHTS = {
    "search_with_contacts": [0, 0, 0, 0, 1, 1, 2, 4, 7, 14, 13],
    "search_no_contacts": [1, 1, 2, 3, 4, 6, 7, 8, 5, 3, 1],
    "search_no_results": [5, 4, 5, 5, 4, 3, 2, 1, 1, 0, 0],
}

COMMENTS: dict[str, dict[str, list[str | None]]] = {
    "search_with_contacts": {
        "promoter": [
            "Found three companies hiring in my territory with the right people to call.",
            "Having the superintendent and the BD director on one card saved me an afternoon.",
            "This replaced an hour of LinkedIn digging. Sent two intro emails already.",
            "Plain-English search plus contacts is exactly what my team needed.",
            None,
        ],
        "passive": [
            "Good contacts for some companies, but a few had left the firm.",
            "Useful. I'd love phone numbers more often.",
            None,
        ],
        "detractor": ["One contact out of ten companies isn't enough to work with."],
    },
    "search_no_contacts": {
        "promoter": ["The hiring signal alone is useful for timing my outreach."],
        "passive": [
            "Great list of who's hiring, but no one to call. I still have to research names.",
            "Companies were right, contacts were missing. Half the job done.",
            "I'd pay more if it found the decision-makers too.",
            None,
        ],
        "detractor": [
            "Without contacts this is just a job board.",
            "No names for any company. I'll go back to my old process.",
            "The companies are fine but I can't act on this.",
            None,
        ],
    },
    "search_no_results": {
        "promoter": [None],
        "passive": ["Nothing came back. Maybe my search was too narrow?"],
        "detractor": [
            "Zero results for a market I know is hiring.",
            "Searched twice, got nothing both times.",
            "Didn't understand my search at all.",
            None,
        ],
    },
}


def _category(score: int) -> str:
    return "promoter" if score >= 9 else "passive" if score >= 7 else "detractor"


def _intent(rng: random.Random, progress: float) -> str:
    # progress 0 = eight weeks ago, 1 = today. Contact coverage improves over the period.
    with_contacts = 0.18 + 0.50 * progress
    no_results = 0.22 - 0.16 * progress
    roll = rng.random()
    if roll < with_contacts:
        return "search_with_contacts"
    if roll < with_contacts + no_results:
        return "search_no_results"
    return "search_no_contacts"


def _meta(rng: random.Random, intent: str) -> dict[str, Any]:
    query, industry, location = rng.choice(MARKETS)
    if intent == "search_no_results":
        results, with_contacts = 0, 0
    else:
        results = rng.randint(3, 14)
        with_contacts = (
            rng.randint(1, max(1, round(results * 0.7))) if intent == "search_with_contacts" else 0
        )
    return {
        "results": results,
        "with_contacts": with_contacts,
        "contact_coverage": round(with_contacts / results, 2) if results else 0,
        "query": query,
        "industry": industry,
        "location": location,
    }


def build_sample(
    survey: models.Survey,
    *,
    now: datetime,
    count: int = DEFAULT_COUNT,
    seed: int | None = DEMO_SEED,
) -> list[models.Response]:
    rng = random.Random(seed)
    rows = []
    for _ in range(count):
        age = timedelta(days=rng.uniform(0.2, WEEKS * 7))
        progress = 1 - age / timedelta(weeks=WEEKS)
        intent = _intent(rng, progress)
        score = rng.choices(range(11), weights=SCORE_WEIGHTS[intent])[0]
        rows.append(
            models.Response(
                customer_id=survey.customer_id,
                survey_id=survey.id,
                intent=intent,
                score=score,
                comment=rng.choice(COMMENTS[intent][_category(score)]),
                respondent_id=f"sample_{secrets.token_hex(8)}",
                meta=_meta(rng, intent),
                is_demo=True,
                created_at=now - age,
            )
        )
    return rows
