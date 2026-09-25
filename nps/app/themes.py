"""AI comment themes: one Claude call summarizes comments per search outcome.

Only comment text, score and outcome label are sent (no ids, metadata or survey details).
Every quote in the answer must appear in a real comment; anything else is dropped.
"""

import hashlib
import json
import logging
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from app.config import Settings

log = logging.getLogger(__name__)

MODEL = "claude-opus-5"
MAX_COMMENTS = 300
CACHE_SECONDS = 600
TIMEOUT_SECONDS = 60.0

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "groups": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "outcome": {"type": "string"},
                    "themes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "summary": {"type": "string"},
                                "count": {"type": "integer"},
                                "quotes": {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["title", "summary", "count", "quotes"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["outcome", "themes"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["groups"],
    "additionalProperties": False,
}

INSTRUCTIONS = (
    "You are analyzing Net Promoter Score survey comments for Beacon, a B2B prospecting tool. "
    "Each comment has a 0-10 score and the outcome of the user's search (whether contacts "
    "were found).\n\n"
    "For each outcome that has comments, identify up to 3 recurring themes, most common first. "
    "For each theme give a short title, a one-sentence summary written for a product team, how "
    "many comments express it, and 1-2 supporting quotes.\n\n"
    "Quotes must be copied verbatim from the comments below (a contiguous excerpt is fine). "
    "Never paraphrase inside a quote and never invent one. Use the outcome names exactly as "
    "written."
)


class Theme(BaseModel):
    title: str
    summary: str
    count: int
    quotes: list[str]


class OutcomeThemes(BaseModel):
    outcome: str
    themes: list[Theme]


class ThemesResult(BaseModel):
    groups: list[OutcomeThemes]


@dataclass(frozen=True)
class CommentIn:
    outcome: str
    score: int
    text: str


class ThemesError(Exception):
    def __init__(self, message: str, status: int = 502) -> None:
        super().__init__(message)
        self.status = status


def default_client_factory(settings: Settings) -> Any:
    import anthropic  # imported lazily so the app runs without the AI feature configured

    return anthropic.Anthropic(
        api_key=settings.anthropic_api_key, timeout=TIMEOUT_SECONDS, max_retries=1
    )


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def verify_quotes(quotes: Sequence[str], comments: Sequence[str]) -> list[str]:
    """Keep only quotes that are real excerpts (ignoring case and whitespace)."""
    corpus = [_norm(c) for c in comments]
    return [q for q in quotes if _norm(q) and any(_norm(q) in c for c in corpus)]


def _prompt(comments: Sequence[CommentIn]) -> str:
    lines = [f"[{c.outcome}] score {c.score}: {c.text}" for c in comments]
    return INSTRUCTIONS + "\n\nComments:\n" + "\n".join(lines)


class ThemeService:
    def __init__(self, factory: Callable[[Settings], Any] = default_client_factory) -> None:
        self.factory = factory
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}

    def summarize(self, settings: Settings, comments: Sequence[CommentIn]) -> dict[str, Any]:
        comments = list(comments)[:MAX_COMMENTS]
        if not comments:
            return {"groups": [], "analyzed": 0}
        if not settings.anthropic_api_key:
            raise ThemesError("AI summary is off: set ANTHROPIC_API_KEY on this service.", 503)

        key = hashlib.sha256(
            json.dumps([MODEL, [c.__dict__ for c in comments]], sort_keys=True).encode()
        ).hexdigest()
        cached = self._cache.get(key)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]

        try:
            response = self.factory(settings).beta.messages.create(
                model=MODEL,
                max_tokens=8000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_config={
                    "effort": "medium",
                    "format": {"type": "json_schema", "schema": SCHEMA},
                },
                messages=[{"role": "user", "content": _prompt(comments)}],
            )
        except Exception:  # SDK, network or timeout errors: never break the console
            log.exception("AI themes request failed")
            raise ThemesError("The AI summary couldn't be generated. Please try again.") from None

        if response.stop_reason in ("refusal", "max_tokens"):
            log.warning("AI themes stopped early: %s", response.stop_reason)
            raise ThemesError("The AI summary couldn't be completed. Please try again.")

        text = next((b.text for b in response.content if b.type == "text"), "")
        try:
            result = ThemesResult.model_validate_json(text)
        except ValidationError:
            log.warning("AI themes returned an unexpected shape")
            raise ThemesError("The AI summary came back malformed. Please try again.") from None

        texts = [c.text for c in comments]
        for group in result.groups:
            for theme in group.themes:
                theme.quotes = verify_quotes(theme.quotes, texts)

        payload = {"groups": result.model_dump()["groups"], "analyzed": len(comments)}
        self._cache[key] = (time.monotonic(), payload)
        return payload
