import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.short_url import ShortURL


class ClickEvent(Base):
    """
    Append-only click log for analytics.

   
    """
    __tablename__ = "click_events"
    __table_args__ = (
        Index("ix_click_events_short_url_clicked", "short_url_id", "clicked_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    short_url_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("short_urls.id", ondelete="CASCADE"), nullable=False
    )
    clicked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    referrer: Mapped[str | None] = mapped_column(String(512), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    device_type: Mapped[str | None] = mapped_column(String(32), nullable=True)   # mobile/desktop/tablet/bot
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)   # from IP geolocation, if enabled
    ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)       # hashed, never raw IP (privacy)

    short_url: Mapped["ShortURL"] = relationship(back_populates="clicks")
