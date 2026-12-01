from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    Response,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.config import Settings
from app.deps import get_app_settings, get_db
from app.schemas import ResponseIn
from app.security import frame_ancestors, hash_ip, strip_query
from app.templating import STATIC_DIR, templates

router = APIRouter()

DEDUPE_WINDOW = timedelta(hours=24)
RATE_WINDOW = timedelta(hours=1)


def find_active_survey(db: Session, slug: str) -> models.Survey | None:
    return db.scalar(
        select(models.Survey).where(models.Survey.slug == slug, models.Survey.active.is_(True))
    )


def as_utc(value: datetime | None) -> datetime | None:
    # SQLite returns naive datetimes; everything is stored in UTC.
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def audience_mode_on(survey: models.Survey, now: datetime) -> bool:
    until = as_utc(survey.audience_until)
    return until is not None and until > now


def client_ip(request: Request) -> str:
    # Behind Railway's proxy the real client is the last hop the proxy appended;
    # earlier hops are client-controlled and cannot be trusted.
    forwarded = request.headers.get("x-forwarded-for", "")
    hops = [h.strip() for h in forwarded.split(",") if h.strip()]
    if hops:
        return hops[-1]
    return request.client.host if request.client else "unknown"


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


@router.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    # The service's only human-facing page is the admin dashboard.
    return RedirectResponse("/analytics", status_code=303)


@router.get("/healthz")
def healthz() -> dict[str, bool]:
    return {"ok": True}


@router.get("/widget.js")
def widget_js() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "widget.js",
        media_type="application/javascript",
        headers={"Cache-Control": "public, max-age=300"},
    )


@router.get("/embed", response_class=HTMLResponse)
def embed(
    request: Request,
    survey: str = "",
    intent: str = "general",
    rid: str = "",
    uid: str = "",
    page: str = "",
    ref: str = "",
    db: Session = Depends(get_db),
) -> Response:
    found = find_active_survey(db, survey)
    if found is None:
        return HTMLResponse(
            "Survey not found",
            status_code=404,
            headers={"Content-Security-Policy": "frame-ancestors 'none'"},
        )
    config = {
        "survey": found.slug,
        "intent": intent,
        "respondentId": rid,
        "externalUserId": uid or None,
        "pageUrl": page or None,
        "referrer": ref or None,
    }
    response = templates.TemplateResponse(
        request,
        "embed.html",
        {"question": found.question, "config": config, "look": models.survey_look(found.look)},
    )
    response.headers["Content-Security-Policy"] = (
        f"frame-ancestors {frame_ancestors(found.allowed_origins)}"
    )
    return response


@router.get("/s/{slug}", response_class=HTMLResponse)
def standalone_survey(
    request: Request, slug: str, i: str = "live_audience", db: Session = Depends(get_db)
) -> Response:
    """Full-page survey for phones (e.g. a QR code in a presentation). No host site needed."""
    found = find_active_survey(db, slug)
    if found is None:
        return HTMLResponse("Survey not found", status_code=404)
    config = {
        "survey": found.slug,
        "intent": i,
        "respondentId": "",  # generated and remembered on the phone by embed.js
        "externalUserId": None,
        "pageUrl": str(request.url.replace(query="")),
        "referrer": None,
        "meta": {"source": "qr"},
        "standalone": True,
    }
    return templates.TemplateResponse(
        request,
        "embed.html",
        {
            "question": found.question,
            "config": config,
            "standalone": True,
            "look": models.survey_look(found.look),
        },
    )


@router.get("/demo", response_class=HTMLResponse, include_in_schema=False)
def demo(
    request: Request,
    survey: str = "",
    intent: str = "general",
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    if settings.app_env == "production":
        return HTMLResponse("Not found", status_code=404)
    surveys = db.scalars(select(models.Survey).where(models.Survey.active.is_(True))).all()
    chosen = survey or (surveys[0].slug if surveys else "")
    return templates.TemplateResponse(
        request,
        "demo.html",
        {
            "surveys": surveys,
            "survey": chosen,
            "intent": intent,
            "base_url": str(request.base_url).rstrip("/"),
        },
    )


@router.post("/api/responses", status_code=201)
def create_response(
    body: ResponseIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> Response:
    found = find_active_survey(db, body.survey)
    if found is None:
        return error(404, "Survey not found")

    now = datetime.now(UTC)
    ip_hash = hash_ip(client_ip(request), settings.ip_hash_salt)

    recent_from_ip = db.scalar(
        select(func.count())
        .select_from(models.Response)
        .where(models.Response.ip_hash == ip_hash, models.Response.created_at > now - RATE_WINDOW)
    )
    limit = (
        settings.audience_rate_limit_per_hour
        if audience_mode_on(found, now)
        else settings.rate_limit_per_hour
    )
    if (recent_from_ip or 0) >= limit:
        return error(429, "Too many responses, please try again later")

    duplicate = db.scalar(
        select(models.Response.id).where(
            models.Response.respondent_id == body.respondent_id,
            models.Response.survey_id == found.id,
            models.Response.intent == body.intent,
            models.Response.created_at > now - DEDUPE_WINDOW,
        )
    )
    if duplicate:
        return error(409, "You have already answered this survey")

    row = models.Response(
        customer_id=found.customer_id,
        survey_id=found.id,
        intent=body.intent,
        score=body.score,
        comment=body.comment,
        respondent_id=body.respondent_id,
        external_user_id=body.external_user_id,
        page_url=strip_query(body.page_url),
        referrer=strip_query(body.referrer),
        meta=body.metadata,
        ip_hash=ip_hash,
        created_at=now,
    )
    db.add(row)
    db.commit()
    return JSONResponse({"id": row.id}, status_code=201)
