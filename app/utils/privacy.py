"""
We never store raw client IPs (privacy-by-design / GDPR-friendlier). A salted
hash is stored instead, which is enough for rough uniqueness/abuse analysis
without retaining PII.
"""
import hashlib

from app.core.config import settings


def hash_ip(ip: str) -> str:
    if not ip:
        return ""
    salted = f"{settings.SECRET_KEY}:{ip}"
    return hashlib.sha256(salted.encode()).hexdigest()
