from app.core.config import settings
from app.utils.base62 import generate_short_code


def test_generated_code_has_configured_length():
    code = generate_short_code()
    assert len(code) == settings.SHORT_CODE_LENGTH


def test_generated_code_uses_only_configured_alphabet():
    code = generate_short_code()
    assert all(ch in settings.SHORT_CODE_ALPHABET for ch in code)


def test_generated_codes_are_not_trivially_predictable():
    codes = {generate_short_code() for _ in range(200)}
    # With a 56-char alphabet and length 7, collisions across 200 samples
    # should be astronomically unlikely -- this guards against a broken
    # generator that always returns the same value.
    assert len(codes) == 200
