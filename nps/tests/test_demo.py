from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app import models
from app.filters import ResponseFilter
from app.nps import summarize
from app.queries import filtered_scores

BEACON = "https://beacon.example"


def add_response(db, survey, score, *, intent="general", is_demo=False, ago=timedelta(0), rid=None):
    row = models.Response(
        customer_id=survey.customer_id,
        survey_id=survey.id,
        intent=intent,
        score=score,
        comment=f"score {score}",
        respondent_id=rid or f"resp_{score:02d}_{int(ago.total_seconds())}_{int(is_demo)}",
        is_demo=is_demo,
        created_at=datetime.now(UTC) - ago,
    )
    db.add(row)
    db.commit()
    return row


def csrf(client):
    page = client.get("/admin/demo")
    return page.text.split('name="csrf" value="')[1].split('"')[0]


@pytest.fixture
def demo_settings(settings):
    settings.demo_beacon_url = BEACON
    return settings


def test_demo_page_and_data_require_login(client):
    assert client.get("/admin/demo", follow_redirects=False).status_code == 303
    assert client.get("/admin/demo/data", follow_redirects=False).status_code == 303


def test_demo_page_frames_beacon_when_configured(demo_settings, admin, survey):
    r = admin.get("/admin/demo")
    assert r.status_code == 200
    assert f'src="{BEACON}"' in r.text


def test_demo_site_url_may_include_a_path(settings, admin, survey):
    settings.demo_beacon_url = BEACON + "/start?x=1"
    r = admin.get("/admin/demo")
    assert f'src="{BEACON}/start?x=1"' in r.text
    assert f'"beaconOrigin": "{BEACON}"' in r.text


def test_invalid_demo_site_url_is_ignored(settings, admin, survey):
    settings.demo_beacon_url = "javascript:alert(1)"
    r = admin.get("/admin/demo")
    assert "javascript:alert" not in r.text
    assert "DEMO_BEACON_URL" in r.text


def test_demo_page_explains_missing_beacon_url(admin, survey):
    r = admin.get("/admin/demo")
    assert r.status_code == 200
    assert "DEMO_BEACON_URL" in r.text


def test_data_endpoint_matches_summarize(admin, db, survey):
    for score, ago in [(10, 1), (9, 2), (6, 3), (8, 4)]:
        add_response(db, survey, score, ago=timedelta(hours=ago))
    r = admin.get(f"/admin/demo/data?survey={survey.id}")
    assert r.status_code == 200
    body = r.json()
    expected = summarize(filtered_scores(db, ResponseFilter(survey=survey.id)))
    assert body["summary"]["nps"] == expected.nps == 25
    assert body["summary"]["count"] == 4
    assert body["summary"]["average"] == expected.average
    assert body["distribution"][10] == 1
    assert [r["score"] for r in body["responses"]] == [10, 9, 8, 6]


def test_data_endpoint_can_exclude_sample_data(admin, db, survey):
    add_response(db, survey, 10)
    add_response(db, survey, 0, is_demo=True)
    assert admin.get(f"/admin/demo/data?survey={survey.id}").json()["summary"]["count"] == 2
    real_only = admin.get(f"/admin/demo/data?survey={survey.id}&demo=0").json()
    assert real_only["summary"]["count"] == 1
    assert real_only["responses"][0]["is_demo"] is False


def test_sample_load_and_remove_touch_only_demo_rows(admin, db, survey):
    real = add_response(db, survey, 7)
    token = csrf(admin)
    r = admin.post("/admin/demo/sample", data={"csrf": token, "survey": survey.id})
    assert r.status_code == 200, r.text
    added = r.json()["added"]
    assert added > 10
    rows = db.scalars(select(models.Response).where(models.Response.survey_id == survey.id)).all()
    assert len(rows) == added + 1
    # loading again replaces instead of piling up
    admin.post("/admin/demo/sample", data={"csrf": token, "survey": survey.id})
    db.expire_all()
    assert len(db.scalars(select(models.Response)).all()) == added + 1

    r = admin.post("/admin/demo/sample/delete", data={"csrf": token, "survey": survey.id})
    assert r.json()["deleted"] == added
    db.expire_all()
    assert [row.id for row in db.scalars(select(models.Response)).all()] == [real.id]


def test_reset_removes_only_real_rows_after_start(admin, db, survey):
    old = add_response(db, survey, 9, ago=timedelta(hours=2))
    sample = add_response(db, survey, 3, is_demo=True, ago=timedelta(minutes=1))
    start = datetime.now(UTC) - timedelta(minutes=5)
    new_id = add_response(db, survey, 10, ago=timedelta(minutes=1)).id
    old_id, sample_id = old.id, sample.id
    token = csrf(admin)
    r = admin.post(
        "/admin/demo/reset",
        data={"csrf": token, "survey": survey.id, "since": start.isoformat()},
    )
    assert r.status_code == 200, r.text
    assert r.json()["deleted"] == 1
    db.expire_all()
    remaining = {row.id for row in db.scalars(select(models.Response)).all()}
    assert remaining == {old_id, sample_id}
    assert new_id not in remaining


def test_reset_rejects_bad_since(admin, survey):
    r = admin.post(
        "/admin/demo/reset", data={"csrf": csrf(admin), "survey": survey.id, "since": "yesterday"}
    )
    assert r.status_code == 400


@pytest.mark.parametrize(
    "path", ["/admin/demo/sample", "/admin/demo/sample/delete", "/admin/demo/reset"]
)
def test_demo_posts_require_csrf(admin, survey, path):
    r = admin.post(path, data={"survey": survey.id, "since": datetime.now(UTC).isoformat()})
    assert r.status_code == 403


def test_unknown_survey_is_404(admin):
    r = admin.post("/admin/demo/sample", data={"csrf": csrf(admin), "survey": "nope"})
    assert r.status_code == 404
