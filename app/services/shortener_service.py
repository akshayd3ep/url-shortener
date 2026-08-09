"""
Core shortening/redirect business logic.

Read path (redirect) is optimized separately from the write path (create)
since redirects dominate traffic by orders of magnitude in a real URL
shortener (typical read:write ratios are 100:1 to 1000:1). See
`resolve_short_code` for the cache-aside strategy.
"""
import uuid
from datetime import UTC, datetime, timedelta

from redis.asyncio import Redis
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    AliasAlreadyTakenError,
    CodeGenerationExhaustedError,
    ShortURLExpiredError,
    ShortURLInactiveError,
    ShortURLNotFoundError,
)
from app.core.logging import get_logger
from app.models.short_url import ShortURL
from app.utils.base62 import generate_short_code

logger = get_logger(__name__)

MAX_GENERATION_ATTEMPTS = 5
NEGATIVE_CACHE_TTL_SECONDS = 30  # short TTL so a later legit creation isn't blocked long


class ShortenerService:
    def __init__(self, db: AsyncSession, redis: Redis):
        self.db = db
        self.redis = redis

    # ---------- write path ----------

    async def create_short_url(
        self,
        long_url: str,
        owner_id: uuid.UUID | None = None,
        custom_alias: str | None = None,
        expires_in_days: int | None = None,
    ) -> ShortURL:
        expires_at = None
        if expires_in_days:
            expires_at = datetime.now(UTC) + timedelta(days=expires_in_days)

        if custom_alias:
            return await self._create_with_code(
                long_url, custom_alias, owner_id, expires_at, is_custom_alias=True
            )

        last_error: Exception | None = None
        for attempt in range(1, MAX_GENERATION_ATTEMPTS + 1):
            code = generate_short_code()
            try:
                return await self._create_with_code(long_url, code, owner_id, expires_at, is_custom_alias=False)
            except AliasAlreadyTakenError as exc:
                last_error = exc
                logger.warning("short_code_collision", attempt=attempt, code=code)
                continue

        logger.error("short_code_generation_exhausted", attempts=MAX_GENERATION_ATTEMPTS)
        raise CodeGenerationExhaustedError() from last_error

    async def _create_with_code(
        self,
        long_url: str,
        code: str,
        owner_id: uuid.UUID | None,
        expires_at: datetime | None,
        is_custom_alias: bool,
    ) -> ShortURL:
        short_url = ShortURL(
            short_code=code,
            long_url=long_url,
            owner_id=owner_id,
            expires_at=expires_at,
            is_custom_alias=is_custom_alias,
        )
        self.db.add(short_url)
        try:
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise AliasAlreadyTakenError() from exc

        await self.db.refresh(short_url)
        return short_url

    # ---------- read path (redirect) ----------

    async def resolve_short_code(self, code: str) -> str:
        """
        Cache-aside lookup used on the hot redirect path.

       
        """
        cache_key = f"url:{code}"
        cached = await self.redis.get(cache_key)
        if cached is not None:
            if cached == "__TOMBSTONE__":
                raise ShortURLNotFoundError()
            return cached

        result = await self.db.execute(select(ShortURL).where(ShortURL.short_code == code))
        short_url = result.scalar_one_or_none()

        if short_url is None:
            await self.redis.set(cache_key, "__TOMBSTONE__", ex=NEGATIVE_CACHE_TTL_SECONDS)
            raise ShortURLNotFoundError()

        if not short_url.is_active:
            raise ShortURLInactiveError()

        if short_url.expires_at and short_url.expires_at < datetime.now(UTC):
            raise ShortURLExpiredError()

        await self.redis.set(cache_key, short_url.long_url, ex=settings.CACHE_TTL_SECONDS)
        return short_url.long_url

    async def record_click(self, code: str) -> None:
        """Fire-and-forget increment; called as a background task from the route."""
        await self.db.execute(
            update(ShortURL).where(ShortURL.short_code == code).values(click_count=ShortURL.click_count + 1)
        )
        await self.db.commit()

    async def invalidate_cache(self, code: str) -> None:
        await self.redis.delete(f"url:{code}")

    # ---------- management ----------

    async def get_by_code_for_owner(self, code: str, owner_id: uuid.UUID) -> ShortURL:
        result = await self.db.execute(
            select(ShortURL).where(ShortURL.short_code == code, ShortURL.owner_id == owner_id)
        )
        short_url = result.scalar_one_or_none()
        if short_url is None:
            raise ShortURLNotFoundError()
        return short_url

    async def list_for_owner(self, owner_id: uuid.UUID, limit: int = 50, offset: int = 0) -> tuple[list[ShortURL], int]:
        items_result = await self.db.execute(
            select(ShortURL)
            .where(ShortURL.owner_id == owner_id)
            .order_by(ShortURL.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list(items_result.scalars().all())

        count_result = await self.db.execute(select(ShortURL).where(ShortURL.owner_id == owner_id))
        total = len(count_result.all())
        return items, total

    async def deactivate(self, code: str, owner_id: uuid.UUID) -> None:
        short_url = await self.get_by_code_for_owner(code, owner_id)
        short_url.is_active = False
        await self.db.commit()
        await self.invalidate_cache(code)
