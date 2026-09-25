from datetime import UTC, datetime
from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.nps import classify
from app.outcomes import label_for, outcome_line

PACKAGE_DIR = Path(__file__).resolve().parent
STATIC_DIR = PACKAGE_DIR / "static"
TEMPLATES_DIR = PACKAGE_DIR / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _as_utc(value: datetime) -> datetime:
    # SQLite hands back naive datetimes; everything is stored in UTC.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def fmt_datetime(value: datetime | None) -> str:
    return _as_utc(value).strftime("%Y-%m-%d %H:%M UTC") if value else ""


def fmt_iso(value: datetime | None) -> str:
    return _as_utc(value).isoformat() if value else ""


def fmt_number(value: float | int | None, suffix: str = "") -> str:
    if value is None:
        return "–"
    text = f"{value:g}" if isinstance(value, float) else str(value)
    return text + suffix


templates.env.filters["dt"] = fmt_datetime
templates.env.filters["num"] = fmt_number
templates.env.globals["classify"] = classify
templates.env.filters["outcome"] = outcome_line
templates.env.filters["intent_label"] = label_for
