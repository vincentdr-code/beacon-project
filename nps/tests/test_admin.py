import re

from sqlalchemy import select

from app import models


def csrf(client, path="/admin/customers"):
    page = client.get(path)
    return page.text.split('name="csrf" value="')[1].split('"')[0]


def visible_text(html: str) -> str:
    """Page text a person sees: tags, attribute values and <script> blocks removed."""
    html = re.sub(r"<script\b.*?</script>", " ", html, flags=re.S)
    return re.sub(r"<[^>]+>", " ", html)


def test_create_customer_generates_hidden_id(admin, db):
    r = admin.post(
        "/admin/customers",
        data={"csrf": csrf(admin), "name": "Northwind Outfitters"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    c = db.scalar(select(models.Customer).where(models.Customer.name == "Northwind Outfitters"))
    assert c is not None and c.slug == "northwind-outfitters"


def test_admin_post_without_csrf_is_403(admin):
    r = admin.post("/admin/customers", data={"name": "X"})
    assert r.status_code == 403


def test_same_customer_name_twice_gets_a_distinct_id(admin, db, survey):
    r = admin.post(
        "/admin/customers", data={"csrf": csrf(admin), "name": "Acme"}, follow_redirects=False
    )
    assert r.status_code == 303
    slugs = sorted(db.scalars(select(models.Customer.slug)).all())
    assert slugs == ["acme", "acme-2"]


def test_create_survey_with_origins(admin, db, survey):
    token = csrf(admin, "/admin/surveys/new")
    r = admin.post(
        "/admin/surveys/new",
        data={
            "csrf": token,
            "customer_id": survey.customer_id,
            "name": "Beacon app",
            "question": "How likely are you to recommend Beacon to a colleague?",
            "allowed_origins": "https://beacon.example/\r\nhttp://localhost:3000",
            "active": "on",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303, r.text
    s = db.scalar(select(models.Survey).where(models.Survey.name == "Beacon app"))
    assert s is not None
    assert s.slug == "beacon-app"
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
            "question": "Q?",
            "allowed_origins": "https://ok.example\nnot a url; frame-ancestors *",
        },
    )
    assert r.status_code == 400
    assert "not a valid origin" in r.text


def test_edit_survey_keeps_its_id_when_renamed(admin, db, survey):
    # Existing installs reference the id, so renaming must never change it.
    token = csrf(admin, f"/admin/surveys/{survey.id}/edit")
    r = admin.post(
        f"/admin/surveys/{survey.id}/edit",
        data={
            "csrf": token,
            "customer_id": survey.customer_id,
            "name": "Renamed survey",
            "question": survey.question,
            "allowed_origins": "https://host.example",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    db.refresh(survey)
    assert survey.name == "Renamed survey"
    assert survey.slug == "acme-main"
    assert survey.active is False


def test_survey_list_has_copy_button_not_raw_code(admin, survey):
    r = admin.get("/admin/surveys")
    text = visible_text(r.text)
    assert "Copy install code" in text
    assert "<textarea" not in r.text
    assert "widget.js" not in text  # no code on screen
    # ...but it is ready to copy, HTML-escaped inside the button's attribute
    assert 'data-copy="&lt;script src=&#34;http://testserver/widget.js&#34;' in r.text
    assert "/static/admin.js" in r.text


def test_admin_pages_never_say_slug(admin, survey):
    for path in [
        "/admin/customers",
        "/admin/surveys",
        "/admin/surveys/new",
        f"/admin/surveys/{survey.id}/edit",
        "/admin/demo",
    ]:
        text = visible_text(admin.get(path).text).lower()
        assert "slug" not in text, path
        assert "acme-main" not in text, path


def _survey_form(survey, **overrides):
    data = {
        "customer_id": survey.customer_id,
        "name": "Game",
        "question": "How likely are you to recommend the game?",
        "allowed_origins": "https://game.example",
        "active": "on",
        "look": "arcade",
    }
    data.update(overrides)
    return data


def test_create_survey_with_arcade_look(admin, db, survey):
    token = csrf(admin, "/admin/surveys/new")
    r = admin.post(
        "/admin/surveys/new",
        data={"csrf": token, **_survey_form(survey)},
        follow_redirects=False,
    )
    assert r.status_code == 303, r.text
    s = db.scalar(select(models.Survey).where(models.Survey.name == "Game"))
    assert s is not None and s.look == "arcade"


def test_unknown_survey_look_is_rejected(admin, survey):
    token = csrf(admin, "/admin/surveys/new")
    r = admin.post(
        "/admin/surveys/new", data={"csrf": token, **_survey_form(survey, look="red; } *")}
    )
    assert r.status_code == 400
    assert "Choose a survey look." in r.text


def test_survey_form_shows_current_look(admin, db, survey):
    survey.look = "arcade"
    db.commit()
    r = admin.get(f"/admin/surveys/{survey.id}/edit")
    assert "Survey look" in r.text
    assert '<option value="arcade" selected>' in r.text
