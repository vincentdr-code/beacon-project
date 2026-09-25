import pytest

from tests.conftest import HOST_ORIGIN


@pytest.mark.parametrize("path", ["/admin/login", "/analytics", "/admin/demo", "/healthz"])
def test_admin_and_api_pages_cannot_be_framed(client, path):
    r = client.get(path, follow_redirects=False)
    assert r.headers["content-security-policy"] == "frame-ancestors 'none'"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_embed_keeps_its_own_frame_policy(client, survey):
    r = client.get("/embed", params={"survey": "acme-main"})
    assert r.headers["content-security-policy"] == f"frame-ancestors 'self' {HOST_ORIGIN}"
    assert r.headers["x-content-type-options"] == "nosniff"


def test_widget_script_gets_nosniff(client):
    r = client.get("/widget.js")
    assert r.headers["x-content-type-options"] == "nosniff"


def test_hsts_only_when_cookies_are_secure(client, app):
    assert "strict-transport-security" not in client.get("/healthz").headers
    app.state.settings.cookie_secure = True
    assert "max-age=" in client.get("/healthz").headers["strict-transport-security"]


def test_admin_page_header_on_authenticated_page(admin):
    r = admin.get("/admin/surveys")
    assert r.headers["content-security-policy"] == "frame-ancestors 'none'"
