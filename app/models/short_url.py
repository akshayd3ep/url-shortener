import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.click_event import ClickEvent
    from app.models.user import User


class ShortURL(Base):
    """
    Core mapping table: short_code -> long_url.

    Design notes:
    - short_code is the natural lookup key on the hot redirect path, so it
      has its own unique index (in addition to being useful as a candidate PK).
      A surrogate UUID PK is used instead so short_code can be regenerated /
      aliased without touching foreign keys elsewhere.
    - click_count is denormalized onto this row for O(1) reads on the
      dashboard; authoritative click history lives in click_events for
      analytics/audit and is updated asynchronously.
    - expires_at + is_active let links be soft-disabled or time-boxed
      without a delete (keeps analytics history intact).
    """
    __tablename__ = "short_urls"
    __table_args__ = (
        Index("ix_short_urls_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    short_code: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    long_url: Mapped[str] = mapped_column(String(2048), nullable=False)

    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    is_custom_alias: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    click_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped["User"] = relationship(back_populates="urls")
    clicks: Mapped[list["ClickEvent"]] = relationship(back_populates="short_url", cascade="all, delete-orphan")
