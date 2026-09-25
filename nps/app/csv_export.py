import csv
import io
import json
from collections.abc import Iterable

from app import models
from app.nps import classify
from app.templating import fmt_iso

COLUMNS = [
    "response_id",
    "created_at",
    "customer",
    "survey",
    "intent",
    "score",
    "category",
    "comment",
    "external_user_id",
    "page_url",
    "referrer",
    "metadata",
    "is_sample",
]

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: str) -> str:
    """Stop spreadsheets from executing comment text as a formula (CSV injection)."""
    return "'" + value if value.startswith(FORMULA_PREFIXES) else value


def rows_to_csv(rows: Iterable[models.Response]) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for r in rows:
        values = [
            r.id,
            fmt_iso(r.created_at),
            r.customer.name,
            r.survey.name,
            r.intent,
            str(r.score),
            classify(r.score),
            r.comment or "",
            r.external_user_id or "",
            r.page_url or "",
            r.referrer or "",
            json.dumps(r.meta) if r.meta else "",
            "yes" if r.is_demo else "",
        ]
        writer.writerow([safe_cell(v) for v in values])
    return out.getvalue()
