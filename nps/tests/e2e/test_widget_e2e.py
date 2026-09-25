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
E2E_ADMIN_PASSWORD = "e2e-only-password"  # throwaway, test server only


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
    # Like Beacon: the widget only opens when asked (data-auto="false").
    (tmp / "manual.html").write_text(
        "<!doctype html><html><body><h1>Manual host</h1>"
        # Reported before the loader arrives, so this also exercises the call queue.
        "<script>window.BeaconNPS = {q: [['setContext', {intent: 'search_no_contacts', "
        "meta: {results: 3, with_contacts: 0, query: 'Test market'}}]]};</script>"
        f'<script src="{nps_origin}/widget.js" data-survey="acme-main" '
        'data-intent="general" data-auto="false" async></script></body></html>',
        encoding="utf-8",
    )
    handler = partial(SimpleHTTPRequestHandler, directory=str(tmp))
    host_server = ThreadingHTTPServer(("127.0.0.1", host_port), handler)
    threading.Thread(target=host_server.serve_forever, daemon=True).start()

    env = {
        **os.environ,
        "DATABASE_URL": db_url,
        "ADMIN_PASSWORD": E2E_ADMIN_PASSWORD,
        "SESSION_SECRET": "e2e-session-secret",
        "DEMO_BEACON_URL": f"{host_origin}/manual.html",
    }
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


def test_show_message_is_ignored_unless_it_comes_from_the_nps_parent(page, stack):
    page.goto(stack["host"] + "/manual.html")
    page.wait_for_function("window.BeaconNPS && window.BeaconNPS.__loaded")
    # Same-window message (wrong source, wrong origin) must not open the widget.
    page.evaluate("window.postMessage({type: 'nps:show', intent: 'x'}, '*')")
    page.wait_for_timeout(800)
    assert page.locator("[data-beacon-nps]").count() == 0


def test_demo_console_full_path(page, stack):
    page.goto(stack["nps"] + "/admin/demo")
    page.get_by_label("Password").fill(E2E_ADMIN_PASSWORD)
    page.get_by_role("button", name="Log in").click()
    page.wait_for_url("**/admin/demo")

    page.get_by_role("button", name="Start demo").click()
    site = page.frame_locator("#site-frame")
    site.get_by_role("heading", name="Manual host").wait_for()
    page.wait_for_timeout(500)  # let the loader inside the host finish initialising
    page.get_by_role("button", name="Show survey now").click()

    widget = site.frame_locator('iframe[title="Feedback survey"]')
    widget.get_by_role("button", name="7", exact=True).click()
    widget.get_by_label("What is the main reason for your score?").fill("Demo console works")
    widget.get_by_role("button", name="Submit").click()
    widget.get_by_text("Thank you for your feedback.").wait_for()

    # Keyboard focus is inside the host's iframe now, so use the tab rather than the "2" key.
    page.get_by_role("tab", name="2 · Score & analytics").click()
    row = page.locator("#responses tr", has_text="Demo console works")
    row.wait_for(timeout=10_000)
    assert row.locator(".badge").inner_text() == "7"
    # Blank intent in the console: the host's reported search outcome is used.
    assert "Results, no contacts" in page.locator("#breakdown").inner_text()
    assert "3 results · 0 with contacts" in row.inner_text()

    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="Reset demo").click()
    page.locator("#demo-status", has_text="Removed 1").wait_for(timeout=10_000)


def test_audience_vote_from_a_phone_reaches_tab_3(browser, stack):
    # The presenter's screen.
    console = browser.new_page(viewport={"width": 1400, "height": 900})
    console.goto(stack["nps"] + "/admin/demo")
    console.get_by_label("Password").fill(E2E_ADMIN_PASSWORD)
    console.get_by_role("button", name="Log in").click()
    console.wait_for_url("**/admin/demo")
    console.get_by_role("tab", name="3 · Audience").click()
    console.get_by_role("button", name="Open voting (2 h)").click()
    console.locator("#audience-state", has_text="Voting open").wait_for()
    console.wait_for_function(
        "() => { const i = document.getElementById('audience-qr');"
        " return i.complete && i.naturalWidth > 0; }"
    )
    assert console.locator("#audience-url").inner_text().endswith("/s/acme-main")

    # A student's phone.
    phone = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    phone.goto(stack["nps"] + "/s/acme-main")
    phone.get_by_role("button", name="10", exact=True).tap()
    phone.get_by_label("What is the main reason for your score?").fill("Loved the live demo")
    phone.get_by_role("button", name="Submit").tap()
    phone.get_by_text("Thank you for your feedback.").wait_for()

    console.locator("#audience-feed li", has_text="Loved the live demo").wait_for(timeout=10_000)
    assert console.locator('[data-aud="count"]').inner_text() == "1"
    assert console.locator('[data-aud="nps"]').inner_text() == "+100"
    console.close()
    phone.close()
