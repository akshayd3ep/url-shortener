"""
Centralized application configuration using pydantic-settings.

All configuration is loaded from environment variables (or a .env file in
local development). Nothing is hardcoded so the same image can be promoted
across dev -> staging -> prod without code changes.
"""
from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- App ---
    APP_NAME: str = "URL Shortener"
    ENVIRONMENT: Literal["local", "staging", "production", "test"] = "local"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    BASE_HOST: str = "http://localhost:8000"  # used to build short links in responses

    # --- Security ---
    SECRET_KEY: str = Field(..., min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24h
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7d

    # --- Database ---
    DATABASE_URL: PostgresDsn
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30
    DB_ECHO: bool = False

    # --- Redis (cache + rate limiting) ---
    REDIS_URL: RedisDsn = "redis://localhost:6379/0"
    CACHE_TTL_SECONDS: int = 60 * 60 * 6  # 6h hot-cache for redirects

    # --- Short code generation ---
    SHORT_CODE_LENGTH: int = 7
    SHORT_CODE_ALPHABET: str = "23456789abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ"
    # no 0/O/1/l/I above, to avoid visually-ambiguous short codes
    CUSTOM_ALIAS_MAX_LENGTH: int = 30
    MAX_URL_LENGTH: int = 2048

    # --- Rate limiting ---
    RATE_LIMIT_CREATE: str = "20/minute"
    RATE_LIMIT_REDIRECT: str = "300/minute"

    # --- CORS ---
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    # --- Observability ---
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = True

    @field_validator("SHORT_CODE_ALPHABET")
    @classmethod
    def alphabet_must_be_unique(cls, v: str) -> str:
        if len(set(v)) != len(v):
            raise ValueError("SHORT_CODE_ALPHABET must contain unique characters")
        if len(v) < 16:
            raise ValueError("SHORT_CODE_ALPHABET too small for safe collision rate")
        return v


@lru_cache
def get_settings() -> Settings:
    """Settings are cached so the .env file / environment is parsed once per process."""
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
