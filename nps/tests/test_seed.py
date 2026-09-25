import pytest
from sqlalchemy import func, select

from app import models
from app.seed import SeedRefused, seed


def count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def test_seed_creates_fictional_data(db):
    seed(db, app_env="development")
    assert count(db, models.Customer) == 3
    assert count(db, models.Survey) == 4
    assert count(db, models.Response) == 50
    intents = set(db.scalars(select(models.Response.intent)).all())
    assert {"signup", "onboarding", "support", "renewal"} <= intents
    scores = set(db.scalars(select(models.Response.score)).all())
    assert min(scores) <= 6 and max(scores) >= 9


def test_seed_is_idempotent_unless_reset(db):
    seed(db, app_env="development")
    seed(db, app_env="development")
    assert count(db, models.Response) == 50
    seed(db, app_env="development", reset=True)
    assert count(db, models.Response) == 50


def test_seed_refuses_in_production(db):
    with pytest.raises(SeedRefused):
        seed(db, app_env="production")
    assert count(db, models.Customer) == 0
