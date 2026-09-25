"""Development-only sample data: `python -m app.seed [--reset]`.

All customers here are fictional. Real customers (e.g. Beacon) are created in /admin.
"""

import argparse
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import models
from app.config import get_settings
from app.db import make_engine, make_session_factory

SEED_SLUGS = ("northwind-outfitters", "lumen-health", "harbor-and-pine")

CUSTOMERS = [
    ("Northwind Outfitters", "northwind-outfitters", "Dana Reyes", "dana@northwind.example"),
    ("Lumen Health", "lumen-health", "Sam Okafor", "sam@lumen.example"),
    ("Harbor & Pine Realty", "harbor-and-pine", "Jo Lindqvist", "jo@harborpine.example"),
]

SURVEYS = [
    ("northwind-outfitters", "Online store", "northwind-store"),
    ("northwind-outfitters", "Support desk", "northwind-support"),
    ("lumen-health", "Patient portal", "lumen-portal"),
    ("harbor-and-pine", "Client app", "harbor-client"),
]

INTENTS = ["signup", "onboarding", "support", "renewal", "general"]

COMMENTS = {
    "promoter": [
        "Setup took five minutes and everything just worked.",
        "The team answered my question within the hour.",
        "Exactly what we needed, and the pricing is fair.",
        "I've already recommended it to two colleagues.",
        "Clean, fast, and easy to explain to my team.",
        None,
    ],
    "passive": [
        "Does the job, but the reporting could be clearer.",
        "Good overall. Mobile could use some polish.",
        "Fine for now; we'll see how renewal pricing looks.",
        "Solid, though onboarding emails felt repetitive.",
        None,
    ],
    "detractor": [
        "Checkout failed twice before it went through.",
        "Waited three days for a support reply.",
        "Too expensive for what we actually use.",
        "Couldn't find the export button anywhere.",
        "The app logged me out constantly on my phone.",
        None,
    ],
}


class SeedRefused(RuntimeError):
    pass


def _score(rng: random.Random) -> int:
    # Skewed toward promoters so the sample NPS looks like a real, decent product.
    return rng.choices(range(11), weights=[2, 1, 1, 2, 2, 3, 4, 7, 9, 10, 9])[0]


def seed(db: Session, *, app_env: str, reset: bool = False, rng_seed: int = 7) -> int:
    if app_env == "production":
        raise SeedRefused("Refusing to seed a production database (APP_ENV=production).")

    existing = db.scalars(select(models.Customer).where(models.Customer.slug.in_(SEED_SLUGS))).all()
    if existing and not reset:
        return 0
    if existing:
        ids = [c.id for c in existing]
        db.execute(delete(models.Response).where(models.Response.customer_id.in_(ids)))
        db.execute(delete(models.Survey).where(models.Survey.customer_id.in_(ids)))
        db.execute(delete(models.Customer).where(models.Customer.id.in_(ids)))
        db.flush()

    customers: dict[str, models.Customer] = {}
    for name, slug, contact, email in CUSTOMERS:
        customers[slug] = models.Customer(
            name=name, slug=slug, primary_contact_name=contact, primary_contact_email=email
        )
        db.add(customers[slug])
    db.flush()

    surveys = []
    for customer_slug, name, slug in SURVEYS:
        survey = models.Survey(
            customer_id=customers[customer_slug].id,
            name=name,
            slug=slug,
            allowed_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
        )
        db.add(survey)
        surveys.append(survey)
    db.flush()

    rng = random.Random(rng_seed)
    now = datetime.now(UTC)
    for i in range(50):
        survey = surveys[i % len(surveys)]
        intent = INTENTS[i % len(INTENTS)]
        score = _score(rng)
        category = "promoter" if score >= 9 else "passive" if score >= 7 else "detractor"
        db.add(
            models.Response(
                customer_id=survey.customer_id,
                survey_id=survey.id,
                intent=intent,
                score=score,
                comment=rng.choice(COMMENTS[category]),
                respondent_id=f"seed_{i:06d}",
                created_at=now - timedelta(days=rng.uniform(0, 90)),
            )
        )
    db.commit()
    return 50


def main() -> None:
    parser = argparse.ArgumentParser(description="Insert fictional sample data.")
    parser.add_argument("--reset", action="store_true", help="replace existing sample data")
    args = parser.parse_args()
    settings = get_settings()
    session_factory = make_session_factory(make_engine(settings.database_url))
    with session_factory() as db:
        created = seed(db, app_env=settings.app_env, reset=args.reset)
    print(f"Inserted {created} sample responses." if created else "Sample data already present.")


if __name__ == "__main__":
    main()
