"""
Short code generation strategy.

"""
import secrets

from app.core.config import settings


def generate_short_code(length: int | None = None) -> str:
    alphabet = settings.SHORT_CODE_ALPHABET
    n = length or settings.SHORT_CODE_LENGTH
    return "".join(secrets.choice(alphabet) for _ in range(n))
