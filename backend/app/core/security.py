"""Argon2 password hashing, JWT token management, and refresh-token hashing."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import Settings

_hasher = PasswordHasher()


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its stored Argon2 hash."""
    try:
        return _hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, ValueError):
        return False


def hash_token(raw_token: str) -> str:
    """Compute a SHA-256 hex digest so raw refresh tokens are never stored in DB."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    user_id: uuid.UUID,
    role: str,
    settings: Settings,
) -> tuple[str, datetime]:
    """Create a short-lived signed JWT access token."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_at


def create_refresh_token(settings: Settings) -> tuple[str, str, datetime]:
    """Generate an opaque cryptographically random refresh token + SHA-256 hash."""
    raw = secrets.token_urlsafe(48)
    digest = hash_token(raw)
    expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)
    return raw, digest, expires_at


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Verify signature, expiration, and token type claim for an access JWT."""
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Token type must be 'access'.")
    return payload
