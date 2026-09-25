from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import models
from app.config import Settings
from app.db import Base
from app.main import create_app

ADMIN_PASSWORD = "correct-horse"
HOST_ORIGIN = "https://host.example"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        database_url="sqlite://",
        admin_password=ADMIN_PASSWORD,
        session_secret="test-secret",
        ip_hash_salt="test-salt",
        rate_limit_per_hour=5,
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    application = create_app(settings)
    Base.metadata.create_all(application.state.engine)
    return application


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


@pytest.fixture
def db(app: FastAPI) -> Iterator[Session]:
    with app.state.session_factory() as session:
        yield session


@pytest.fixture
def survey(db: Session) -> models.Survey:
    customer = models.Customer(name="Acme", slug="acme")
    db.add(customer)
    db.flush()
    s = models.Survey(
        customer_id=customer.id, name="Main", slug="acme-main", allowed_origins=[HOST_ORIGIN]
    )
    db.add(s)
    db.commit()
    return s


@pytest.fixture
def admin(client: TestClient) -> TestClient:
    r = client.post(
        "/admin/login",
        data={"password": ADMIN_PASSWORD, "next": "/analytics"},
        follow_redirects=False,
    )
    assert r.status_code == 303, r.text
    return client
