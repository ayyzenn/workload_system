"""Administrative Bearer-token authorization for destructive system operations."""

from __future__ import annotations

import hmac
import logging

from fastapi import Request

from app.core.config import Settings, get_settings
from app.core.exceptions import UnauthorizedError

logger = logging.getLogger(__name__)

# Minimum entropy for a usable admin token. Short values are treated as unset.
MIN_ADMIN_TOKEN_LENGTH = 16

# Exact strings that must never be accepted (case-insensitive).
_INSECURE_ADMIN_TOKENS = frozenset(
    {
        "fwms",
        "admin",
        "password",
        "secret",
        "token",
        "changeme",
        "admin_token",
        "fwms_admin_token",
        "password123",
        "admin123",
        "changeme123",
        "1234567890123456",
        "replace-me-with-output-of-secrets-token-urlsafe-32",
    }
)

_UNAUTHORIZED_MESSAGE = "Administrative authorization required"


def is_usable_admin_token(token: str | None) -> bool:
    """True when ``token`` is present and not an obviously insecure value."""
    if token is None:
        return False
    candidate = token.strip()
    if len(candidate) < MIN_ADMIN_TOKEN_LENGTH:
        return False
    if candidate.casefold() in _INSECURE_ADMIN_TOKENS:
        return False
    if candidate.lower().startswith("replace-me"):
        return False
    return True


def usable_admin_token(settings: Settings | None = None) -> str | None:
    """Return the configured token if it is usable; otherwise None. Never log it."""
    cfg = settings if settings is not None else get_settings()
    token = cfg.fwms_admin_token
    if not is_usable_admin_token(token):
        return None
    return token


def assert_production_admin_token(settings: Settings | None = None) -> None:
    """Refuse to boot outside development when the admin token is missing/weak."""
    cfg = settings if settings is not None else get_settings()
    if cfg.is_development:
        return
    if usable_admin_token(cfg) is None:
        raise RuntimeError(
            "Refusing to start: FWMS_ADMIN_TOKEN is missing or too weak. "
            "Set a long random value, for example: "
            'python -c "import secrets; print(secrets.token_urlsafe(32))".'
        )


def _tokens_match(provided: str, expected: str) -> bool:
    """Constant-time compare; length mismatch is not distinguished to callers."""
    provided_b = provided.encode("utf-8")
    expected_b = expected.encode("utf-8")
    if len(provided_b) != len(expected_b):
        hmac.compare_digest(expected_b, expected_b)
        return False
    return hmac.compare_digest(provided_b, expected_b)


def _bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization")
    if not header:
        return None
    scheme, _, remainder = header.partition(" ")
    if scheme.lower() != "bearer":
        return None
    token = remainder.strip()
    return token or None


def require_admin(request: Request) -> None:
    """FastAPI dependency: require ``Authorization: Bearer <FWMS_ADMIN_TOKEN>``."""
    expected = usable_admin_token()
    provided = _bearer_token(request)
    if expected is None:
        logger.warning(
            "Administrative endpoint blocked: FWMS_ADMIN_TOKEN is not configured"
        )
        raise UnauthorizedError(_UNAUTHORIZED_MESSAGE)
    if provided is None or not _tokens_match(provided, expected):
        raise UnauthorizedError(_UNAUTHORIZED_MESSAGE)
