"""Browser test: a host page on one origin embeds the widget served from another origin."""

import os
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.db import Base, make_engine

pytestmark = pytest.mark.e2e
ROOT = Path(__file__).resolve().parents[2]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def stack(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, str]]:
    tmp = tmp_path_factory.mktemp("e2e")
    db_url = f"sqlite:///{(tmp / 'e2e.db').as_posix()}"
    nps_port, host_port = free_port(), free_port()
    # Different hostnames make these two different origins, like Beacon and the NPS service.
    nps_origin = f"http://localhost:{nps_port}"
    host_origin = f"http://127.0.0.1:{host_port}"

    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        customer = models.Customer(name="Acme", slug="acme")
        db.add(customer)
        db.flush()
        db.add(
            models.Survey(
                customer_id=customer.id,
                name="Main",
                slug="acme-main",
                allowed_origins=[host_origin],
            )
        )
        db.commit()

    (tmp / "index.html").write_text(
        "<!doctype html><html><body><h1>Host site</h1>"
        f'<script src="{nps_origin}/widget.js" data-survey="acme-main" '
        'data-intent="prospect_search" async></script></body></html>',
        encoding="utf-8",
    )
    handler = partial(SimpleHTTPRequestHandler, directory=str(tmp))
    host_server = ThreadingHTTPServer(("127.0.0.1", host_port), handler)
    threading.Thread(target=host_server.serve_forever, daemon=True).start()

    env = {**os.environ, "DATABASE_URL": db_url, "ADMIN_PASSWORD": "x", "SESSION_SECRET": "x"}
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:create_app",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            str(nps_port),
        ],
        cwd=ROOT,
        env=env,
    )
    try:
        for _ in range(100):
            try:
                if httpx.get(f"{nps_origin}/healthz").status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.1)
        else:
            raise RuntimeError("NPS server did not start")
        yield {"host": host_origin, "nps": nps_origin, "db_url": db_url}
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        host_server.shutdown()


def test_submit_from_embedded_widget(page, stack):
    page.goto(stack["host"] + "/index.html")
    frame = page.frame_locator('iframe[title="Feedback survey"]')
    frame.get_by_role("button", name="9", exact=True).click()
    frame.get_by_label("What is the main reason for your score?").fill("Found two good leads")
    frame.get_by_role("button", name="Submit").click()
    frame.get_by_text("Thank you for your feedback.").wait_for()

    with Session(make_engine(stack["db_url"])) as db:
        rows = db.scalars(select(models.Response)).all()
    assert len(rows) == 1
    assert rows[0].score == 9
    assert rows[0].intent == "prospect_search"
    assert rows[0].comment == "Found two good leads"
    assert rows[0].page_url == stack["host"] + "/index.html"

    # Frequency cap: the same browser does not get asked again after submitting.
    page.reload()
    page.wait_for_timeout(1500)
    assert page.locator("[data-beacon-nps]").count() == 0
