"""Fictional sample responses for the admin demo console (flagged is_demo, removable)."""

import random
import secrets
from datetime import datetime, timedelta

from app import models

SAMPLE_INTENTS = ["prospect_search", "prospect_search", "contact_results", "general"]

SAMPLE_COMMENTS = {
    "promoter": [
        "Found three companies hiring in my territory in under a minute.",
        "The plain-English search is the killer feature. No filters to fiddle with.",
        "Contacts were exactly the decision-makers I needed.",
        "Replaced an afternoon of LinkedIn digging.",
        None,
    ],
    "passive": [
        "Useful, but I wish I could save searches.",
        "Good results, though a couple of contacts had left the company.",
        "Would love an export to my CRM.",
        None,
    ],
    "detractor": [
        "Search returned recruiting firms instead of real employers.",
        "No contacts found for half the companies.",
        "Too slow on my phone.",
        None,
    ],
}


def _score(rng: random.Random) -> int:
    return rng.choices(range(11), weights=[1, 1, 1, 1, 2, 2, 3, 6, 8, 10, 9])[0]


def build_sample(
    survey: models.Survey, *, now: datetime, count: int = 24, seed: int | None = None
) -> list[models.Response]:
    rng = random.Random(seed)
    rows = []
    for i in range(count):
        score = _score(rng)
        category = "promoter" if score >= 9 else "passive" if score >= 7 else "detractor"
        rows.append(
            models.Response(
                customer_id=survey.customer_id,
                survey_id=survey.id,
                intent=SAMPLE_INTENTS[i % len(SAMPLE_INTENTS)],
                score=score,
                comment=rng.choice(SAMPLE_COMMENTS[category]),
                respondent_id=f"sample_{secrets.token_hex(8)}",
                is_demo=True,
                created_at=now - timedelta(days=rng.uniform(1, 30)),
            )
        )
    return rows
