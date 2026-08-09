
from redis.asyncio import ConnectionPool, Redis

from app.core.config import settings

_pool = ConnectionPool.from_url(str(settings.REDIS_URL), decode_responses=True, max_connections=50)


def get_redis() -> Redis:
   
    return Redis(connection_pool=_pool)


async def close_redis_pool() -> None:
    await _pool.disconnect()
