from sqlalchemy import select

from app import models
from tests.conftest import HOST_ORIGIN


def payload(**overrides):
    base = {
        "survey": "acme-main",
        "intent": "signup",
        "score": 9,
        "comment": "Easy to use",
        "respondentId": "resp_12345",
        "pageUrl": "https://host.example/signup?email=a@b.com#top",
    }
    return {**base, **overrides}


def test_root_redirects_to_analytics(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/analytics"


def test_healthz(client):
    assert client.get("/healthz").json() == {"ok": True}


def test_widget_js_is_served_as_javascript(client):
    r = client.get("/widget.js")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/javascript")
    assert "BeaconNPS" in r.text


def test_embed_sets_frame_ancestors_from_survey(client, survey):
    r = client.get(
        "/embed", params={"survey": "acme-main", "intent": "signup", "rid": "resp_12345"}
    )
    assert r.status_code == 200
    assert r.headers["content-security-policy"] == f"frame-ancestors 'self' {HOST_ORIGIN}"
    assert survey.question in r.text


def test_embed_unknown_survey_is_404_and_unframeable(client):
    r = client.get("/embed", params={"survey": "nope"})
    assert r.status_code == 404
    assert r.headers["content-security-policy"] == "frame-ancestors 'none'"


def test_embed_escapes_intent_in_config(client, survey):
    r = client.get("/embed", params={"survey": "acme-main", "intent": "</script><script>x()"})
    assert "</script><script>x()" not in r.text


def test_demo_page_only_outside_production(client, app, survey):
    r = client.get("/demo")
    assert r.status_code == 200
    assert 'data-survey="acme-main"' in r.text
    app.state.settings.app_env = "production"
    assert client.get("/demo").status_code == 404


def test_post_stores_response_with_derived_customer(client, db, survey):
    r = client.post("/api/responses", json=payload(customerId="evil"))
    assert r.status_code == 201, r.text
    row = db.get(models.Response, r.json()["id"])
    assert row is not None
    assert row.customer_id == survey.customer_id
    assert row.survey_id == survey.id
    assert row.intent == "signup"
    assert row.page_url == "https://host.example/signup"
    assert len(row.ip_hash) == 64


def test_post_bad_score_is_422_json_error(client, survey):
    r = client.post("/api/responses", json=payload(score=11))
    assert r.status_code == 422
    assert "error" in r.json()


def test_post_unknown_or_inactive_survey_is_404(client, db, survey):
    assert client.post("/api/responses", json=payload(survey="nope")).status_code == 404
    survey.active = False
    db.commit()
    assert client.post("/api/responses", json=payload()).status_code == 404


def test_post_duplicate_within_24h_is_409(client, survey):
    assert client.post("/api/responses", json=payload()).status_code == 201
    assert client.post("/api/responses", json=payload(score=3)).status_code == 409
    # a different intent is a different question, so it is allowed
    assert client.post("/api/responses", json=payload(intent="renewal")).status_code == 201


def test_post_rate_limited_per_ip(client, db, survey):
    for i in range(5):
        r = client.post("/api/responses", json=payload(respondentId=f"resp_{i:08d}"))
        assert r.status_code == 201
    r = client.post("/api/responses", json=payload(respondentId="resp_99999999"))
    assert r.status_code == 429
    assert len(db.scalars(select(models.Response)).all()) == 5


def test_rate_limit_uses_last_forwarded_hop(client, survey):
    # A client can prepend fake hops; the proxy-appended last hop is what counts.
    for i in range(5):
        headers = {"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.7"}
        body = payload(respondentId=f"resp_{i:08d}")
        assert client.post("/api/responses", json=body, headers=headers).status_code == 201
    headers = {"X-Forwarded-For": "10.9.9.9, 203.0.113.7"}
    body = payload(respondentId="resp_77777777")
    assert client.post("/api/responses", json=body, headers=headers).status_code == 429


PIXEL_FONT = "Press+Start+2P"


def test_embed_default_look_has_no_pixel_font(client, survey):
    r = client.get("/embed", params={"survey": "acme-main"})
    assert 'class="look-default"' in r.text
    assert PIXEL_FONT not in r.text


def test_embed_arcade_look(client, db, survey):
    survey.look = "arcade"
    db.commit()
    r = client.get("/embed", params={"survey": "acme-main"})
    assert 'class="look-arcade"' in r.text
    assert PIXEL_FONT in r.text


def test_standalone_page_uses_the_survey_look(client, db, survey):
    survey.look = "arcade"
    db.commit()
    r = client.get("/s/acme-main")
    assert 'class="standalone look-arcade"' in r.text


def test_unknown_stored_look_renders_default(client, db, survey):
    survey.look = "neon-goth"
    db.commit()
    r = client.get("/embed", params={"survey": "acme-main"})
    assert 'class="look-default"' in r.text
