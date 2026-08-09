"""
Import all models here so SQLAlchemy's declarative registry sees every
mapped class before relationships are configured (needed for the string-based
relationship() references used across modules, and for Alembic autogenerate).
"""
from app.models.click_event import ClickEvent
from app.models.short_url import ShortURL
from app.models.user import User

__all__ = ["User", "ShortURL", "ClickEvent"]
