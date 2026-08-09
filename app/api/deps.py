import uuid
from collections.abc import AsyncGenerator

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotAuthenticatedError
from app.core.security import decode_token
from app.db.redis import get_redis
from app.db.session import get_db
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


async def get_redis_client() -> AsyncGenerator[Redis, None]:
    client = get_redis()
    try:
        yield client
    finally:
        await client.aclose()


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if token is None:
        raise NotAuthenticatedError()

    payload = decode_token(token)
    if payload is None or payload.get("type") != "access":
        raise NotAuthenticatedError()

    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError):
        raise NotAuthenticatedError() from None

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise NotAuthenticatedError()
    return user


async def get_current_user_optional(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    if token is None:
        return None
    try:
        return await get_current_user(token=token, db=db)
    except NotAuthenticatedError:
        return None
