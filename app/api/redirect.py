"""
The redirect route lives at the root path (GET /{short_code}), separate from
the /api/v1 namespace, because short links need to be as short as possible --
users share `https://sho.rt/abc123`, not `https://sho.rt/api/v1/urls/abc123`.
"""
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import RedirectResponse
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from user_agents import parse as parse_user_agent

from app.api.deps import get_redis_client
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.click_event import ClickEvent
from app.models.short_url import ShortURL
from app.services.shortener_service import ShortenerService
from app.utils.privacy import hash_ip

logger = get_logger(__name__)
router = APIRouter(tags=["redirect"])


async def _log_click(db: AsyncSession, short_code: str, request: Request) -> None:
    """Runs after the response has been sent, so it never adds latency to the redirect."""
    service = ShortenerService(db, redis=None)  # type: ignore[arg-type]  # not used by record_click
    try:
        await service.record_click(short_code)

        ua_string = request.headers.get("user-agent", "")
        ua = parse_user_agent(ua_string)
        device_type = "bot" if ua.is_bot else "mobile" if ua.is_mobile else "tablet" if ua.is_tablet else "desktop"

        result = await db.execute(select(ShortURL).where(ShortURL.short_code == short_code))
        short_url = result.scalar_one_or_none()
        if short_url:
            db.add(ClickEvent(
                short_url_id=short_url.id,
                referrer=request.headers.get("referer"),
                user_agent=ua_string[:512],
                device_type=device_type,
                ip_hash=hash_ip(request.client.host if request.client else ""),
            ))
            await db.commit()
    except Exception:
        logger.exception("click_logging_failed", short_code=short_code)


@router.get("/{short_code}", include_in_schema=False)
async def redirect_to_long_url(
    short_code: str,
    background_tasks: BackgroundTasks,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis_client),
):
    service = ShortenerService(db, redis)
    long_url = await service.resolve_short_code(short_code)
    background_tasks.add_task(_log_click, db, short_code, request)
    return RedirectResponse(url=long_url, status_code=302)
