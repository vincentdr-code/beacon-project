from fastapi.testclient import TestClient

from app.auth import COOKIE_NAME, safe_next
from app.config import Settings
from app.db import Base
from app.main import create_app
from tests.conftest import ADMIN_PASSWORD


def test_admin_unavailable_when_not_configured():
    app = create_app(Settings(_env_file=None, database_url="sqlite://"))
    Base.metadata.create_all(app.state.engine)
    client = TestClient(app)
    assert client.get("/admin/surveys").status_code == 503
    assert client.get("/admin/login").status_code == 503


def test_logged_out_redirects_to_login_with_next(client):
    r = client.get("/admin/surveys?x=1", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/admin/login?next=/admin/surveys%3Fx%3D1"


def test_wrong_password_is_rejected(client):
    r = client.post("/admin/login", data={"password": "nope", "next": "/admin/surveys"})
    assert r.status_code == 401
    assert "Incorrect password" in r.text
    assert COOKIE_NAME not in client.cookies


def test_right_password_sets_cookie_and_grants_access(admin):
    assert COOKIE_NAME in admin.cookies
    assert admin.get("/admin/surveys").status_code == 200


def test_cookie_flags(client):
    r = client.post(
        "/admin/login", data={"password": ADMIN_PASSWORD, "next": "/"}, follow_redirects=False
    )
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_tampered_cookie_is_rejected(client):
    client.cookies.set(COOKIE_NAME, "admin.forged.signature")
    assert client.get("/admin/surveys", follow_redirects=False).status_code == 303


def test_login_redirect_target_is_local_only(client):
    r = client.post(
        "/admin/login",
        data={"password": ADMIN_PASSWORD, "next": "//evil.example/x"},
        follow_redirects=False,
    )
    assert r.headers["location"] == "/analytics"
    assert safe_next("/admin/surveys") == "/admin/surveys"
    assert safe_next("https://evil.example") == "/analytics"
    assert safe_next("/\\evil.example") == "/analytics"


def test_logout_clears_session(admin):
    page = admin.get("/admin/surveys")
    token = page.text.split('name="csrf" value="')[1].split('"')[0]
    r = admin.post("/admin/logout", data={"csrf": token}, follow_redirects=False)
    assert r.status_code == 303
    assert admin.get("/admin/surveys", follow_redirects=False).status_code == 303


def test_login_is_throttled_after_repeated_failures(client):
    for _ in range(10):
        client.post("/admin/login", data={"password": "nope", "next": "/"})
    r = client.post("/admin/login", data={"password": ADMIN_PASSWORD, "next": "/"})
    assert r.status_code == 429
