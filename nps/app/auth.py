"""Single-password admin auth. Kept in one module so it can be swapped for a real IdP later."""

import hashlib
import hmac
import time
from dataclasses import dataclass
from urllib.parse import quote

from fastapi import HTTPException, Request
from itsdangerous import BadSignature, TimestampSigner

from app.config import Settings

COOKIE_NAME = "bnps_admin"
SESSION_MAX_AGE = 7 * 24 * 60 * 60
DEFAULT_NEXT = "/analytics"
MAX_FAILED_LOGINS = 10
FAILED_LOGIN_WINDOW = 15 * 60


@dataclass(frozen=True)
class AdminSession:
    csrf: str


class LoginRequired(Exception):
    def __init__(self, next_path: str) -> None:
        self.next_path = next_path


def is_configured(settings: Settings) -> bool:
    return bool(settings.admin_password and settings.session_secret)


def _signer(settings: Settings) -> TimestampSigner:
    return TimestampSigner(settings.session_secret, salt="bnps-admin-session")


def make_session_token(settings: Settings) -> str:
    return _signer(settings).sign("admin").decode()


def session_is_valid(settings: Settings, token: str | None) -> bool:
    if not token:
        return False
    try:
        return _signer(settings).unsign(token, max_age=SESSION_MAX_AGE) == b"admin"
    except BadSignature:
        return False


def password_matches(settings: Settings, password: str) -> bool:
    return hmac.compare_digest(password.encode(), settings.admin_password.encode())


def csrf_for(settings: Settings, session_token: str) -> str:
    key = f"csrf:{settings.session_secret}".encode()
    return hmac.new(key, session_token.encode(), hashlib.sha256).hexdigest()


def safe_next(target: str | None) -> str:
    if target and target.startswith("/") and not target.startswith(("//", "/\\")):
        return target
    return DEFAULT_NEXT


def require_configured(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    if not is_configured(settings):
        raise HTTPException(503, "Admin is disabled: set ADMIN_PASSWORD and SESSION_SECRET")
    return settings


def require_admin(request: Request) -> AdminSession:
    settings = require_configured(request)
    token = request.cookies.get(COOKIE_NAME)
    if token is None or not session_is_valid(settings, token):
        path = request.url.path + (f"?{request.url.query}" if request.url.query else "")
        raise LoginRequired(path)
    return AdminSession(csrf=csrf_for(settings, token))


def check_csrf(request: Request, session: AdminSession, submitted: str | None) -> None:
    if not submitted or not hmac.compare_digest(submitted, session.csrf):
        raise HTTPException(403, "Invalid form token. Reload the page and try again.")


def login_url(next_path: str) -> str:
    return f"/admin/login?next={quote(next_path, safe='/')}"


class LoginThrottle:
    """In-memory failed-login counter per client. Good enough for a single container."""

    def __init__(self) -> None:
        self._failures: dict[str, list[float]] = {}

    def _recent(self, key: str) -> list[float]:
        cutoff = time.monotonic() - FAILED_LOGIN_WINDOW
        recent = [t for t in self._failures.get(key, []) if t > cutoff]
        self._failures[key] = recent
        return recent

    def blocked(self, key: str) -> bool:
        return len(self._recent(key)) >= MAX_FAILED_LOGINS

    def record_failure(self, key: str) -> None:
        self._recent(key).append(time.monotonic())

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)
