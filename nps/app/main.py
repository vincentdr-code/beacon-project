from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.auth import LoginRequired, LoginThrottle, login_url
from app.config import Settings, get_settings
from app.db import make_engine, make_session_factory
from app.routes import admin, analytics, demo, public
from app.templating import STATIC_DIR
from app.themes import ThemeService, default_client_factory


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Beacon NPS", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.engine = make_engine(settings.database_url)
    app.state.session_factory = make_session_factory(app.state.engine)
    app.state.login_throttle = LoginThrottle()
    # Looked up at call time so tests can swap in a fake Claude client.
    app.state.themes_client_factory = default_client_factory
    app.state.themes = ThemeService(lambda s: app.state.themes_client_factory(s))

    @app.exception_handler(LoginRequired)
    async def _login_required(_request: Request, exc: LoginRequired) -> RedirectResponse:
        return RedirectResponse(login_url(exc.next_path), status_code=303)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first.get("loc", []) if p != "body")
        message = f"{field}: {first.get('msg', 'invalid')}" if field else "Invalid request"
        return JSONResponse({"error": message}, status_code=422)

    @app.middleware("http")
    async def _security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        headers = response.headers
        headers.setdefault("X-Content-Type-Options", "nosniff")
        headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        # Only /embed is meant to be framed, and it sets its own per-survey policy.
        headers.setdefault("Content-Security-Policy", "frame-ancestors 'none'")
        if request.app.state.settings.cookie_secure:
            headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.include_router(public.router)
    app.include_router(admin.router)
    app.include_router(analytics.router)
    app.include_router(demo.router)
    return app
