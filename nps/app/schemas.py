import json
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

MAX_METADATA_BYTES = 2048


class ResponseIn(BaseModel):
    """Collector payload. Everything here comes from an untrusted browser."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    survey: Annotated[str, Field(min_length=1, max_length=100)]
    intent: Annotated[str, Field(pattern=r"^[a-z0-9_-]{1,64}$")] = "general"
    score: Annotated[StrictInt, Field(ge=0, le=10)]
    comment: Annotated[str | None, Field(max_length=1000)] = None
    respondent_id: Annotated[str, Field(alias="respondentId", pattern=r"^[A-Za-z0-9_-]{8,64}$")]
    external_user_id: Annotated[str | None, Field(alias="externalUserId", max_length=128)] = None
    page_url: Annotated[str | None, Field(alias="pageUrl", max_length=2048)] = None
    referrer: Annotated[str | None, Field(max_length=2048)] = None
    metadata: dict[str, Any] | None = None

    @field_validator("comment", mode="before")
    @classmethod
    def _trim_comment(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v

    @field_validator("metadata")
    @classmethod
    def _limit_metadata(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        if v is not None and len(json.dumps(v)) > MAX_METADATA_BYTES:
            raise ValueError(f"metadata must be at most {MAX_METADATA_BYTES} bytes")
        return v
