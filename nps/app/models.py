import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

DEFAULT_QUESTION = "How likely are you to recommend us?"

# Survey looks are CSS presets in static/embed.css; admins pick a name, never write CSS.
SURVEY_LOOKS = {"default": "Default", "arcade": "Arcade"}


def survey_look(value: str | None) -> str:
    """The look to render; anything unknown falls back to the default."""
    return value if value in SURVEY_LOOKS else "default"


def now_utc() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid.uuid4())


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    logo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_contact_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    primary_contact_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    branding: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc, onupdate=now_utc
    )

    surveys: Mapped[list["Survey"]] = relationship(back_populates="customer")


class Survey(Base):
    __tablename__ = "surveys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"))
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    allowed_origins: Mapped[list[str]] = mapped_column(JSON, default=list)
    question: Mapped[str] = mapped_column(String(300), default=DEFAULT_QUESTION)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    look: Mapped[str] = mapped_column(String(20), default="default", server_default="default")
    # While in the future, a live audience can vote from one shared IP (see config).
    audience_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc, onupdate=now_utc
    )

    customer: Mapped[Customer] = relationship(back_populates="surveys")


class Response(Base):
    __tablename__ = "responses"
    __table_args__ = (
        CheckConstraint("score >= 0 AND score <= 10", name="ck_responses_score_range"),
        Index("ix_responses_survey_intent", "survey_id", "intent"),
        Index("ix_responses_created_at", "created_at"),
        Index("ix_responses_customer_id", "customer_id"),
        Index("ix_responses_is_demo", "is_demo"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"))
    survey_id: Mapped[str] = mapped_column(ForeignKey("surveys.id"))
    intent: Mapped[str] = mapped_column(String(64), default="general")
    score: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    respondent_id: Mapped[str] = mapped_column(String(64))
    external_user_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    page_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    referrer: Mapped[str | None] = mapped_column(Text, nullable=True)
    # "metadata" is reserved on SQLAlchemy declarative classes, so the attribute is meta.
    meta: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    ip_hash: Mapped[str] = mapped_column(String(64), default="")
    # Fictional sample rows loaded from the demo console; removable as a set.
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    customer: Mapped[Customer] = relationship()
    survey: Mapped[Survey] = relationship()
