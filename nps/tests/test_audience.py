from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app import models


def csrf(client):
    page = client.get("/admin/demo")
    return page.text.split('name="csrf" value="')[1].split('"')[0]


def vote(client, rid, *, intent="live_audience", headers=None):
    return client.post(
        "/api/responses",
        json={"survey": "acme-main", "intent": intent, "score": 9, "respondentId": rid},
        headers=headers or {},
    )


# ---- standalone survey page -------------------------------------------------------------


def test_standalone_page_serves_survey_for_phones(client, survey):
    r = client.get("/s/acme-main")
    assert r.status_code == 200
    assert survey.question in r.text
    assert '"intent": "live_audience"' in r.text
    assert 'name="viewport"' in r.text
    assert r.headers["content-security-policy"] == "frame-ancestors 'none'"


def test_standalone_page_accepts_intent_override(client, survey):
    assert '"intent": "hallway"' in client.get("/s/acme-main?i=hallway").text


def test_standalone_page_404_for_unknown_or_inactive(client, db, survey):
    assert client.get("/s/nope").status_code == 404
    survey.active = False
    db.commit()
    assert client.get("/s/acme-main").status_code == 404


# ---- QR code ---------------------------------------------------------------------------


def test_qr_requires_admin(client, survey):
    r = client.get(f"/admin/demo/qr.svg?survey={survey.id}", follow_redirects=False)
    assert r.status_code == 303


def test_qr_is_svg_for_the_standalone_url(admin, survey):
    r = admin.get(f"/admin/demo/qr.svg?survey={survey.id}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/svg+xml")
    assert 'xmlns="http://www.w3.org/2000/svg"' in r.text  # required to render in <img>
    assert admin.get("/admin/demo/qr.svg?survey=nope").status_code == 404


# ---- audience mode ----------------------------------------------------------------------


def test_audience_toggle_requires_csrf(admin, survey):
    assert (
        admin.post("/admin/demo/audience", data={"survey": survey.id, "hours": 2}).status_code
        == 403
    )


def test_audience_toggle_sets_and_clears_window(admin, db, survey):
    token = csrf(admin)
    r = admin.post("/admin/demo/audience", data={"csrf": token, "survey": survey.id, "hours": 2})
    assert r.status_code == 200, r.text
    until = datetime.fromisoformat(r.json()["audience_until"])
    assert timedelta(hours=1, minutes=59) < until - datetime.now(UTC) <= timedelta(hours=2)
    db.refresh(survey)
    assert survey.audience_until is not None

    r = admin.post("/admin/demo/audience", data={"csrf": token, "survey": survey.id, "hours": 0})
    assert r.json()["audience_until"] is None
    db.refresh(survey)
    assert survey.audience_until is None


@pytest.mark.parametrize("hours", ["-1", "7", "lots"])
def test_audience_toggle_rejects_bad_hours(admin, survey, hours):
    r = admin.post(
        "/admin/demo/audience", data={"csrf": csrf(admin), "survey": survey.id, "hours": hours}
    )
    assert r.status_code == 400


def test_shared_ip_is_limited_when_audience_mode_is_off(client, survey):
    # conftest sets RATE_LIMIT_PER_HOUR=5 and every TestClient request shares one IP,
    # just like a classroom behind one campus NAT.
    statuses = [vote(client, f"phone_{i:04d}").status_code for i in range(7)]
    assert statuses == [201] * 5 + [429] * 2


def test_audience_mode_lets_a_whole_room_vote_from_one_ip(client, db, survey):
    survey.audience_until = datetime.now(UTC) + timedelta(hours=1)
    db.commit()
    statuses = [vote(client, f"phone_{i:04d}").status_code for i in range(30)]
    assert statuses == [201] * 30
    # dedupe still applies per phone
    assert vote(client, "phone_0000").status_code == 409


def test_expired_audience_mode_falls_back_to_normal_limit(client, db, survey):
    survey.audience_until = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    statuses = [vote(client, f"phone_{i:04d}").status_code for i in range(6)]
    assert statuses[-1] == 429


def test_audience_limit_is_still_a_limit(client, db, app, survey):
    app.state.settings.audience_rate_limit_per_hour = 8
    survey.audience_until = datetime.now(UTC) + timedelta(hours=1)
    db.commit()
    statuses = [vote(client, f"phone_{i:04d}").status_code for i in range(9)]
    assert statuses == [201] * 8 + [429]


# ---- console data -----------------------------------------------------------------------


def test_data_endpoint_reports_audience_window_and_markets(admin, db, survey):
    token = csrf(admin)
    admin.post("/admin/demo/sample", data={"csrf": token, "survey": survey.id})
    admin.post("/admin/demo/audience", data={"csrf": token, "survey": survey.id, "hours": 1})
    body = admin.get(f"/admin/demo/data?survey={survey.id}").json()
    assert body["audience_until"] is not None
    assert 1 <= len(body["markets"]) <= 6
    labels = [m["label"] for m in body["markets"]]
    assert "Aerospace & defense" in labels or "Construction" in labels
    assert all(m["count"] >= 3 for m in body["markets"])
    counts = [m["count"] for m in body["markets"]]
    assert counts == sorted(counts, reverse=True)
    assert body["audience_url"].endswith("/s/acme-main")


def test_audience_rows_are_real_rows(client, db, survey):
    survey.audience_until = datetime.now(UTC) + timedelta(hours=1)
    db.commit()
    vote(client, "phone_9999")
    row = db.scalar(select(models.Response).where(models.Response.respondent_id == "phone_9999"))
    assert row is not None and row.intent == "live_audience" and row.is_demo is False
