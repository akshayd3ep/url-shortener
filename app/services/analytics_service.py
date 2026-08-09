from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ShortURLNotFoundError
from app.models.click_event import ClickEvent
from app.models.short_url import ShortURL


class AnalyticsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_stats(self, short_code: str, owner_id) -> dict:
        result = await self.db.execute(
            select(ShortURL).where(ShortURL.short_code == short_code, ShortURL.owner_id == owner_id)
        )
        short_url = result.scalar_one_or_none()
        if short_url is None:
            raise ShortURLNotFoundError()

        week_ago = datetime.now(UTC) - timedelta(days=7)
        recent_result = await self.db.execute(
            select(func.count(ClickEvent.id)).where(
                ClickEvent.short_url_id == short_url.id, ClickEvent.clicked_at >= week_ago
            )
        )
        clicks_last_7_days = recent_result.scalar_one()

        referrer_result = await self.db.execute(
            select(ClickEvent.referrer, func.count(ClickEvent.id))
            .where(ClickEvent.short_url_id == short_url.id, ClickEvent.referrer.is_not(None))
            .group_by(ClickEvent.referrer)
            .order_by(func.count(ClickEvent.id).desc())
            .limit(5)
        )
        top_referrers = [{"referrer": r, "count": c} for r, c in referrer_result.all()]

        device_result = await self.db.execute(
            select(ClickEvent.device_type, func.count(ClickEvent.id))
            .where(ClickEvent.short_url_id == short_url.id, ClickEvent.device_type.is_not(None))
            .group_by(ClickEvent.device_type)
        )
        device_breakdown = {d or "unknown": c for d, c in device_result.all()}

        return {
            "short_code": short_code,
            "total_clicks": short_url.click_count,
            "clicks_last_7_days": clicks_last_7_days,
            "top_referrers": top_referrers,
            "device_breakdown": device_breakdown,
        }
