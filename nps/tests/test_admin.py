from sqlalchemy import select

from app import models


def csrf(client, path="/admin/customers"):
    page = client.get(path)
    return page.text.split('name="csrf" value="')[1].split('"')[0]


def test_create_customer_generates_slug(admin, db):
    r = admin.post(
        "/admin/customers",
        data={"csrf": csrf(admin), "name": "Northwind Outfitters", "slug": ""},
        follow_redirects=False,
    )
    assert r.status_code == 303
    c = db.scalar(select(models.Customer).where(models.Customer.name == "Northwind Outfitters"))
    assert c is not None and c.slug == "northwind-outfitters"


def test_admin_post_without_csrf_is_403(admin):
    r = admin.post("/admin/customers", data={"name": "X"})
    assert r.status_code == 403


def test_duplicate_customer_slug_shows_error(admin, survey):
    r = admin.post("/admin/customers", data={"csrf": csrf(admin), "name": "Acme 2", "slug": "acme"})
    assert r.status_code == 400
    assert "already in use" in r.text


def test_create_survey_with_origins(admin, db, survey):
    token = csrf(admin, "/admin/surveys/new")
    r = admin.post(
        "/admin/surveys/new",
        data={
            "csrf": token,
            "customer_id": survey.customer_id,
            "name": "Beacon app",
            "slug": "beacon-main",
            "question": "How likely are you to recommend Beacon to a colleague?",
            "allowed_origins": "https://beacon.example/\r\nhttp://localhost:3000",
            "active": "on",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303, r.text
    s = db.scalar(select(models.Survey).where(models.Survey.slug == "beacon-main"))
    assert s is not None
    assert s.allowed_origins == ["https://beacon.example", "http://localhost:3000"]
    assert s.active is True


def test_invalid_origin_is_rejected(admin, survey):
    token = csrf(admin, "/admin/surveys/new")
    r = admin.post(
        "/admin/surveys/new",
        data={
            "csrf": token,
            "customer_id": survey.customer_id,
            "name": "Bad",
            "slug": "bad",
            "question": "Q?",
            "allowed_origins": "https://ok.example\nnot a url; frame-ancestors *",
        },
    )
    assert r.status_code == 400
    assert "not a valid origin" in r.text


def test_edit_survey_deactivates(admin, db, survey):
    token = csrf(admin, f"/admin/surveys/{survey.id}/edit")
    r = admin.post(
        f"/admin/surveys/{survey.id}/edit",
        data={
            "csrf": token,
            "customer_id": survey.customer_id,
            "name": survey.name,
            "slug": survey.slug,
            "question": survey.question,
            "allowed_origins": "https://host.example",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    db.refresh(survey)
    assert survey.active is False


def test_survey_list_shows_embed_snippet(admin, survey):
    r = admin.get("/admin/surveys")
    assert "data-survey=&#34;acme-main&#34;" in r.text or 'data-survey="acme-main"' in r.text
    assert "http://testserver/widget.js" in r.text
