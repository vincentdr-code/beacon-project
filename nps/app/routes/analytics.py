from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.auth import AdminSession, require_admin
from app.csv_export import rows_to_csv
from app.deps import get_db
from app.filters import ResponseFilter
from app.nps import distribution, summarize
from app.queries import filtered_responses, filtered_scores, grouped_by_intent, intent_breakdown
from app.templating import templates

router = APIRouter(prefix="/analytics")

PAGE_LIMIT = 500


@router.get("", response_class=HTMLResponse)
def analytics(
    request: Request,
    db: Session = Depends(get_db),
    session: AdminSession = Depends(require_admin),
) -> Response:
    rf = ResponseFilter.from_params(request.query_params)
    scores = filtered_scores(db, rf)
    rows = filtered_responses(db, rf, limit=PAGE_LIMIT)
    dist = distribution(scores)

    customers = db.scalars(select(models.Customer).order_by(models.Customer.name)).all()
    survey_stmt = select(models.Survey).order_by(models.Survey.name)
    if rf.customer:
        survey_stmt = survey_stmt.where(models.Survey.customer_id == rf.customer)
    surveys = db.scalars(survey_stmt).all()

    return templates.TemplateResponse(
        request,
        "analytics.html",
        {
            "rf": rf,
            "summary": summarize(scores),
            "dist": dist,
            "dist_max": max(dist) or 1,
            "breakdown": intent_breakdown(db, rf),
            "rows": rows,
            "groups": grouped_by_intent(rows, rf.sort) if rf.group == "intent" else [],
            "truncated": len(scores) > len(rows),
            "customers": customers,
            "surveys": surveys,
            "csrf": session.csrf,
            "nav": "analytics",
        },
    )


@router.get("/export.csv")
def export_csv(
    request: Request,
    db: Session = Depends(get_db),
    _session: AdminSession = Depends(require_admin),
) -> Response:
    rf = ResponseFilter.from_params(request.query_params)
    filename = f"nps-responses-{datetime.now(UTC):%Y%m%d}.csv"
    return Response(
        rows_to_csv(filtered_responses(db, rf)),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
