import re

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.auth import (
    COOKIE_NAME,
    SESSION_MAX_AGE,
    AdminSession,
    check_csrf,
    make_session_token,
    password_matches,
    require_admin,
    require_configured,
    safe_next,
)
from app.config import Settings
from app.deps import get_db
from app.routes.public import client_ip
from app.security import is_valid_origin
from app.templating import templates

router = APIRouter(prefix="/admin")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:90]


def unique_slug(db: Session, model: type[models.Customer] | type[models.Survey], name: str) -> str:
    """Internal id derived from the name (never shown to admins); made unique with -2, -3..."""
    base = slugify(name) or model.__tablename__.rstrip("s")
    candidate, n = base, 2
    while db.scalar(select(model.id).where(model.slug == candidate)):
        candidate, n = f"{base}-{n}", n + 1
    return candidate


def base_url(request: Request) -> str:
    return str(request.base_url).rstrip("/")


@router.get("")
def admin_home() -> RedirectResponse:
    return RedirectResponse("/analytics", status_code=303)


@router.get("/login", response_class=HTMLResponse)
def login_form(
    request: Request, next: str = "", _settings: Settings = Depends(require_configured)
) -> Response:
    return templates.TemplateResponse(
        request, "login.html", {"next": safe_next(next), "error": None}
    )


@router.post("/login")
def login(
    request: Request,
    password: str = Form(""),
    next: str = Form(""),
    settings: Settings = Depends(require_configured),
) -> Response:
    throttle = request.app.state.login_throttle
    key = client_ip(request)
    if throttle.blocked(key):
        return templates.TemplateResponse(
            request,
            "login.html",
            {"next": safe_next(next), "error": "Too many attempts. Try again in 15 minutes."},
            status_code=429,
        )
    if not password_matches(settings, password):
        throttle.record_failure(key)
        return templates.TemplateResponse(
            request,
            "login.html",
            {"next": safe_next(next), "error": "Incorrect password."},
            status_code=401,
        )
    throttle.reset(key)
    response = RedirectResponse(safe_next(next), status_code=303)
    response.set_cookie(
        COOKIE_NAME,
        make_session_token(settings),
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return response


@router.post("/logout")
def logout(
    request: Request, csrf: str = Form(""), session: AdminSession = Depends(require_admin)
) -> Response:
    check_csrf(request, session, csrf)
    response = RedirectResponse("/admin/login", status_code=303)
    response.delete_cookie(COOKIE_NAME)
    return response


# ---- customers ---------------------------------------------------------------


def _customers_page(
    request: Request,
    db: Session,
    session: AdminSession,
    error: str | None = None,
    form: dict[str, str] | None = None,
    status_code: int = 200,
) -> Response:
    customers = db.scalars(select(models.Customer).order_by(models.Customer.name)).all()
    return templates.TemplateResponse(
        request,
        "customers.html",
        {
            "customers": customers,
            "csrf": session.csrf,
            "error": error,
            "form": form or {},
            "nav": "customers",
        },
        status_code=status_code,
    )


@router.get("/customers", response_class=HTMLResponse)
def customers(
    request: Request,
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> Response:
    return _customers_page(request, db, session)


@router.post("/customers")
def create_customer(
    request: Request,
    csrf: str = Form(""),
    name: str = Form(""),
    contact_name: str = Form(""),
    contact_email: str = Form(""),
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> Response:
    check_csrf(request, session, csrf)
    form = {
        "name": name,
        "contact_name": contact_name,
        "contact_email": contact_email,
    }
    name = name.strip()
    if not name:
        return _customers_page(request, db, session, "Name is required.", form, 400)
    db.add(
        models.Customer(
            name=name,
            slug=unique_slug(db, models.Customer, name),
            primary_contact_name=contact_name.strip() or None,
            primary_contact_email=contact_email.strip() or None,
        )
    )
    try:
        db.commit()
    except IntegrityError:  # two admins saving the same name at the same instant
        db.rollback()
        error = "That customer was just added. Reload the page and try again."
        return _customers_page(request, db, session, error, form, 400)
    return RedirectResponse("/admin/customers", status_code=303)


# ---- surveys -----------------------------------------------------------------


def _parse_origins(raw: str) -> tuple[list[str], list[str]]:
    origins: list[str] = []
    invalid: list[str] = []
    for line in raw.splitlines():
        value = line.strip().rstrip("/")
        if not value:
            continue
        (origins if is_valid_origin(value) else invalid).append(value)
    return list(dict.fromkeys(origins)), invalid


def _survey_form(
    request: Request,
    db: Session,
    session: AdminSession,
    survey: models.Survey | None,
    form: dict[str, str],
    error: str | None = None,
    status_code: int = 200,
) -> Response:
    customers = db.scalars(select(models.Customer).order_by(models.Customer.name)).all()
    return templates.TemplateResponse(
        request,
        "survey_form.html",
        {
            "survey": survey,
            "customers": customers,
            "form": form,
            "looks": models.SURVEY_LOOKS,
            "csrf": session.csrf,
            "error": error,
            "nav": "surveys",
        },
        status_code=status_code,
    )


def _form_from_survey(survey: models.Survey | None) -> dict[str, str]:
    if survey is None:
        return {
            "customer_id": "",
            "name": "",
            "question": models.DEFAULT_QUESTION,
            "allowed_origins": "",
            "active": "on",
            "look": "default",
        }
    return {
        "customer_id": survey.customer_id,
        "name": survey.name,
        "question": survey.question,
        "allowed_origins": "\n".join(survey.allowed_origins),
        "active": "on" if survey.active else "",
        "look": survey.look,
    }


@router.get("/surveys", response_class=HTMLResponse)
def surveys(
    request: Request,
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> Response:
    rows = db.scalars(
        select(models.Survey)
        .join(models.Customer)
        .order_by(models.Customer.name, models.Survey.name)
    ).all()
    install = {
        s.id: f'<script src="{base_url(request)}/widget.js" data-survey="{s.slug}" '
        'data-intent="general" async></script>'
        for s in rows
    }
    return templates.TemplateResponse(
        request,
        "surveys.html",
        {"surveys": rows, "install": install, "csrf": session.csrf, "nav": "surveys"},
    )


@router.get("/surveys/new", response_class=HTMLResponse)
def new_survey(
    request: Request,
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> Response:
    return _survey_form(request, db, session, None, _form_from_survey(None))


@router.get("/surveys/{survey_id}/edit", response_class=HTMLResponse)
def edit_survey(
    survey_id: str,
    request: Request,
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> Response:
    survey = db.get(models.Survey, survey_id)
    if survey is None:
        return HTMLResponse("Survey not found", status_code=404)
    return _survey_form(request, db, session, survey, _form_from_survey(survey))


@router.post("/surveys/new")
@router.post("/surveys/{survey_id}/edit")
def save_survey(
    request: Request,
    survey_id: str | None = None,
    csrf: str = Form(""),
    customer_id: str = Form(""),
    name: str = Form(""),
    question: str = Form(""),
    allowed_origins: str = Form(""),
    active: str = Form(""),
    look: str = Form("default"),
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> Response:
    check_csrf(request, session, csrf)
    survey = db.get(models.Survey, survey_id) if survey_id else None
    if survey_id and survey is None:
        return HTMLResponse("Survey not found", status_code=404)

    form = {
        "customer_id": customer_id,
        "name": name,
        "question": question,
        "allowed_origins": allowed_origins,
        "active": active,
        "look": look,
    }

    def fail(message: str) -> Response:
        return _survey_form(request, db, session, survey, form, message, 400)

    name, question = name.strip(), question.strip()
    origins, invalid = _parse_origins(allowed_origins)
    if db.get(models.Customer, customer_id) is None:
        return fail("Choose a customer.")
    if not name:
        return fail("Name is required.")
    if not question or len(question) > 300:
        return fail("Question is required (max 300 characters).")
    if look not in models.SURVEY_LOOKS:
        return fail("Choose a survey look.")
    if invalid:
        return fail(
            f"“{invalid[0]}” is not a valid origin. Use scheme and host only, "
            "e.g. https://beacon.up.railway.app"
        )

    target = survey or models.Survey()
    if survey is None:
        # Set once and never changed: installed widgets and QR codes point at it.
        target.slug = unique_slug(db, models.Survey, name)
    target.customer_id = customer_id
    target.name = name
    target.question = question
    target.allowed_origins = origins
    target.active = active == "on"
    target.look = look
    if survey is None:
        db.add(target)
    try:
        db.commit()
    except IntegrityError:  # two admins saving the same name at the same instant
        db.rollback()
        return fail("That survey was just added. Reload the page and try again.")
    return RedirectResponse("/admin/surveys", status_code=303)
