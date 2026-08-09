"""
Distributed rate limiting via slowapi (Redis-backed), so limits are enforced
correctly across multiple app instances/pods -- not just per-process.

In the `test` environment we fall back to slowapi's in-memory storage so the
test suite doesn't need a real Redis instance running.
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings

_storage_uri = "memory://" if settings.ENVIRONMENT == "test" else str(settings.REDIS_URL)

limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=_storage_uri,
    strategy="fixed-window",
)
