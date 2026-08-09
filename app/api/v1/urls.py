from fastapi import APIRouter, Depends, Query, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_current_user_optional, get_redis_client
from app.core.config import settings
from app.core.limiter import limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.url import URLCreateRequest, URLDetailResponse, URLListResponse, URLResponse
from app.services.shortener_service import ShortenerService

router = APIRouter(prefix="/urls", tags=["urls"])


def _to_response(short_url) -> URLResponse:
    return URLResponse(
        short_code=short_url.short_code,
        short_url=f"{settings.BASE_HOST}/{short_url.short_code}",
        long_url=short_url.long_url,
        created_at=short_url.created_at,
        expires_at=short_url.expires_at,
        click_count=short_url.click_count,
        is_active=short_url.is_active,
    )


@router.post("", response_model=URLResponse, status_code=201)
@limiter.limit(settings.RATE_LIMIT_CREATE)
async def create_short_url(
    request: Request,
    payload: URLCreateRequest,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis_client),
    current_user: User | None = Depends(get_current_user_optional),
):
    """Shorten a URL. Works anonymously; if authenticated, the link is tied to the user."""
    service = ShortenerService(db, redis)
    short_url = await service.create_short_url(
        long_url=str(payload.long_url),
        owner_id=current_user.id if current_user else None,
        custom_alias=payload.custom_alias,
        expires_in_days=payload.expires_in_days,
    )
    return _to_response(short_url)


@router.get("", response_model=URLListResponse)
async def list_my_urls(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis_client),
    current_user: User = Depends(get_current_user),
):
    service = ShortenerService(db, redis)
    items, total = await service.list_for_owner(current_user.id, limit, offset)
    return URLListResponse(
        total=total,
        items=[
            URLDetailResponse(id=i.id, **_to_response(i).model_dump())
            for i in items
        ],
    )


@router.delete("/{short_code}", status_code=204)
async def deactivate_short_url(
    short_code: str,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis_client),
    current_user: User = Depends(get_current_user),
):
    service = ShortenerService(db, redis)
    await service.deactivate(short_code, current_user.id)
