from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.config import Settings
from app.db import Base, make_engine, normalize_url

ROOT = Path(__file__).resolve().parent.parent


def test_settings_defaults_ignore_env_file():
    s = Settings(_env_file=None)
    assert s.rate_limit_per_hour == 20
    assert s.app_env == "development"


def test_normalize_url_rewrites_postgres_schemes():
    assert normalize_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("sqlite:///x.db") == "sqlite:///x.db"


@pytest.fixture
def db():
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def _customer(db: Session, slug: str = "acme") -> models.Customer:
    c = models.Customer(name="Acme", slug=slug)
    db.add(c)
    db.flush()
    return c


def test_score_check_constraint_rejects_11(db):
    c = _customer(db)
    s = models.Survey(customer_id=c.id, name="Main", slug="acme-main")
    db.add(s)
    db.flush()
    db.add(
        models.Response(
            customer_id=c.id, survey_id=s.id, intent="general", score=11, respondent_id="r" * 8
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_survey_slug_is_unique(db):
    c = _customer(db)
    db.add(models.Survey(customer_id=c.id, name="A", slug="dup"))
    db.add(models.Survey(customer_id=c.id, name="B", slug="dup"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_survey_defaults(db):
    c = _customer(db)
    s = models.Survey(customer_id=c.id, name="Main", slug="m")
    db.add(s)
    db.flush()
    assert s.active is True
    assert s.allowed_origins == []
    assert s.question == "How likely are you to recommend us?"


def test_migration_matches_models(tmp_path):
    url = f"sqlite:///{(tmp_path / 'm.db').as_posix()}"
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    insp = inspect(create_engine(url))
    for table in Base.metadata.sorted_tables:
        migrated = {c["name"] for c in insp.get_columns(table.name)}
        assert migrated == {c.name for c in table.columns}, table.name
