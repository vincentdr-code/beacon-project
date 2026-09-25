"""Admin demo console: present the host site and live NPS results from one tab."""

import io
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import segno
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import models
from app.auth import AdminSession, check_csrf, require_admin
from app.config import Settings
from app.demo_data import build_sample
from app.deps import get_app_settings, get_db
from app.filters import ResponseFilter
from app.nps import classify, distribution, summarize
from app.outcomes import contact_headline, label_for, outcome_line
from app.queries import (
    filtered_responses,
    filtered_scores,
    intent_breakdown,
    market_breakdown,
    weekly_trend,
)
from app.routes.public import as_utc
from app.security import is_valid_origin
from app.templating import fmt_iso, templates
from app.themes import MAX_COMMENTS, CommentIn, ThemesError, ThemeService

router = APIRouter(prefix="/admin/demo")

LATEST_LIMIT = 50
MAX_RESET_WINDOW = timedelta(hours=12)
MAX_AUDIENCE_HOURS = 6
PREFERRED_SURVEY = "beacon-main"


def _survey_or_404(db: Session, survey_id: str) -> models.Survey:
    survey = db.get(models.Survey, survey_id)
    if survey is None:
        raise HTTPException(404, "Survey not found")
    return survey


def _site(url: str) -> tuple[str, str]:
    """Return (iframe src, origin) for the configured demo site, or blanks if it is invalid."""
    parts = urlsplit(url.strip())
    origin = f"{parts.scheme}://{parts.netloc}"
    if not is_valid_origin(origin):
        return "", ""
    return url.strip(), origin


@router.get("", response_class=HTMLResponse)
def demo_console(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    session: AdminSession = Depends(require_admin),
) -> Response:
    surveys = db.scalars(
        select(models.Survey)
        .join(models.Customer)
        .order_by(models.Customer.name, models.Survey.name)
    ).all()
    default = next(
        (s for s in surveys if s.slug == PREFERRED_SURVEY), surveys[0] if surveys else None
    )
    beacon_url, beacon_origin = _site(settings.demo_beacon_url)
    return templates.TemplateResponse(
        request,
        "demo_console.html",
        {
            "surveys": surveys,
            "default_survey": default,
            "beacon_url": beacon_url,
            "csrf": session.csrf,
            "nav": "demo",
            "config": {
                "beaconOrigin": beacon_origin,
                "surveyId": default.id if default else "",
            },
        },
    )


@router.get("/data")
def demo_data(
    request: Request,
    db: Session = Depends(get_db),
    _session: AdminSession = Depends(require_admin),
) -> JSONResponse:
    rf = ResponseFilter.from_params(request.query_params)
    scores = filtered_scores(db, rf)
    rows = filtered_responses(db, rf, limit=LATEST_LIMIT)
    breakdown = intent_breakdown(db, rf)
    survey = db.get(models.Survey, rf.survey) if rf.survey else None
    until = as_utc(survey.audience_until) if survey else None
    return JSONResponse(
        {
            "audience_until": until.isoformat() if until and until > datetime.now(UTC) else None,
            "audience_url": _audience_url(request, survey) if survey else None,
            "markets": market_breakdown(db, rf),
            "summary": asdict(summarize(scores)),
            "distribution": distribution(scores),
            "breakdown": [
                {"intent": b.intent, "label": label_for(b.intent), **asdict(b.summary)}
                for b in breakdown
            ],
            "headline": contact_headline({b.intent: b.summary for b in breakdown}),
            "trend": weekly_trend(db, rf),
            "responses": [
                {
                    "id": r.id,
                    "score": r.score,
                    "category": classify(r.score),
                    "intent": r.intent,
                    "label": label_for(r.intent),
                    "comment": r.comment,
                    "outcome": outcome_line(r.meta),
                    "created_at": fmt_iso(r.created_at),
                    "is_demo": r.is_demo,
                }
                for r in rows
            ],
            "generated_at": datetime.now(UTC).isoformat(),
        },
        headers={"Cache-Control": "no-store"},
    )


def _audience_url(request: Request, survey: models.Survey) -> str:
    return f"{str(request.base_url).rstrip('/')}/s/{survey.slug}"


@router.get("/qr.svg")
def audience_qr(
    request: Request,
    survey: str = "",
    db: Session = Depends(get_db),
    _session: AdminSession = Depends(require_admin),
) -> Response:
    target = _survey_or_404(db, survey)
    qr = segno.make(_audience_url(request, target), error="m")
    # A full SVG document (with xmlns) so it renders in an <img>; svg_inline() is HTML-only.
    buffer = io.BytesIO()
    qr.save(buffer, kind="svg", scale=10, border=2, dark="#171717", light="#ffffff", xmldecl=False)
    return Response(
        buffer.getvalue(), media_type="image/svg+xml", headers={"Cache-Control": "no-store"}
    )


@router.post("/audience")
def set_audience_mode(
    request: Request,
    csrf: str = Form(""),
    survey: str = Form(""),
    hours: str = Form("0"),
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> JSONResponse:
    """Open (hours > 0) or close (hours = 0) the live-audience window for a survey."""
    check_csrf(request, session, csrf)
    target = _survey_or_404(db, survey)
    try:
        span = float(hours)
    except ValueError:
        raise HTTPException(400, "hours must be a number") from None
    if not 0 <= span <= MAX_AUDIENCE_HOURS:
        raise HTTPException(400, f"hours must be between 0 and {MAX_AUDIENCE_HOURS}")
    target.audience_until = datetime.now(UTC) + timedelta(hours=span) if span else None
    db.commit()
    until = as_utc(target.audience_until)
    return JSONResponse({"audience_until": until.isoformat() if until else None})


@router.post("/themes")
def comment_themes(
    request: Request,
    csrf: str = Form(""),
    survey: str = Form(""),
    demo: str = Form("1"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    session: AdminSession = Depends(require_admin),
) -> JSONResponse:
    """AI summary of recurring comment themes per search outcome (admin-triggered only)."""
    check_csrf(request, session, csrf)
    target = _survey_or_404(db, survey)
    rf = ResponseFilter.from_params({"survey": target.id, "demo": demo, "sort": "newest"})
    rows = [r for r in filtered_responses(db, rf, limit=MAX_COMMENTS * 3) if r.comment]
    comments = [CommentIn(label_for(r.intent), r.score, r.comment or "") for r in rows]
    service: ThemeService = request.app.state.themes
    try:
        return JSONResponse(service.summarize(settings, comments[:MAX_COMMENTS]))
    except ThemesError as exc:
        return JSONResponse({"error": str(exc)}, status_code=exc.status)


@router.post("/sample")
def load_sample(
    request: Request,
    csrf: str = Form(""),
    survey: str = Form(""),
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> JSONResponse:
    check_csrf(request, session, csrf)
    target = _survey_or_404(db, survey)
    # Replace rather than pile up, so loading twice is harmless.
    db.execute(
        delete(models.Response).where(
            models.Response.survey_id == target.id, models.Response.is_demo.is_(True)
        )
    )
    rows = build_sample(target, now=datetime.now(UTC))
    db.add_all(rows)
    db.commit()
    return JSONResponse({"added": len(rows)})


@router.post("/sample/delete")
def remove_sample(
    request: Request,
    csrf: str = Form(""),
    survey: str = Form(""),
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> JSONResponse:
    check_csrf(request, session, csrf)
    target = _survey_or_404(db, survey)
    result = db.execute(
        delete(models.Response).where(
            models.Response.survey_id == target.id, models.Response.is_demo.is_(True)
        )
    )
    db.commit()
    return JSONResponse({"deleted": result.rowcount})  # type: ignore[attr-defined]


@router.post("/reset")
def reset_demo(
    request: Request,
    csrf: str = Form(""),
    survey: str = Form(""),
    since: str = Form(""),
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> JSONResponse:
    """Delete real (non-sample) responses received since the demo started, so it can be rerun."""
    check_csrf(request, session, csrf)
    target = _survey_or_404(db, survey)
    try:
        start = datetime.fromisoformat(since)
    except ValueError:
        raise HTTPException(400, "Invalid start time") from None
    if start.tzinfo is None:
        start = start.replace(tzinfo=UTC)
    if datetime.now(UTC) - start > MAX_RESET_WINDOW:
        raise HTTPException(400, "Demo started too long ago; reset only covers the last 12 hours")
    result = db.execute(
        delete(models.Response).where(
            models.Response.survey_id == target.id,
            models.Response.is_demo.is_(False),
            models.Response.created_at >= start,
        )
    )
    db.commit()
    return JSONResponse({"deleted": result.rowcount})  # type: ignore[attr-defined]
