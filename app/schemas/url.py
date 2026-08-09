import uuid
from datetime import datetime

from pydantic import AnyUrl, BaseModel, ConfigDict, Field, field_validator

from app.core.config import settings


class URLCreateRequest(BaseModel):
    long_url: AnyUrl = Field(..., description="The original URL to shorten")
    custom_alias: str | None = Field(
        None, min_length=3, max_length=settings.CUSTOM_ALIAS_MAX_LENGTH,
        description="Optional custom short code, e.g. 'my-launch'"
    )
    expires_in_days: int | None = Field(None, ge=1, le=3650, description="Optional TTL in days")

    @field_validator("custom_alias")
    @classmethod
    def alias_must_be_url_safe(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not v.replace("-", "").replace("_", "").isalnum():
            raise ValueError("custom_alias may only contain letters, numbers, hyphens and underscores")
        return v


class URLResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    short_code: str
    short_url: str
    long_url: str
    created_at: datetime
    expires_at: datetime | None
    click_count: int
    is_active: bool


class URLDetailResponse(URLResponse):
    id: uuid.UUID


class URLListResponse(BaseModel):
    total: int
    items: list[URLDetailResponse]


class URLStatsResponse(BaseModel):
    short_code: str
    total_clicks: int
    clicks_last_7_days: int
    top_referrers: list[dict]
    device_breakdown: dict[str, int]
