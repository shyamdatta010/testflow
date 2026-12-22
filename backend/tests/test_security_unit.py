"""Unit tests for Argon2 password hashing, JWT tokens, and refresh token hashing."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    hash_password,
    hash_token,
    verify_password,
)


def test_argon2_hash_and_verify() -> None:
    raw = "StrongPass123"
    hashed = hash_password(raw)
    assert hashed != raw
    assert hashed.startswith("$argon2")
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass123", hashed) is False


def test_access_token_roundtrip_and_tamper_rejection() -> None:
    settings = Settings(
        secret_key="unit-test-secret-key-at-least-32-bytes-long",
        access_token_expire_minutes=15,
    )
    uid = uuid.uuid4()
    token, _ = create_access_token(user_id=uid, role="tester", settings=settings)

    decoded = decode_access_token(token, settings)
    assert decoded["sub"] == str(uid)
    assert decoded["role"] == "tester"
    assert decoded["type"] == "access"

    other_settings = Settings(secret_key="different-secret-key-at-least-32-bytes-long")
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(token, other_settings)


def test_expired_access_token_rejected() -> None:
    settings = Settings(secret_key="unit-test-secret-key-at-least-32-bytes-long")
    expired_payload = {
        "sub": str(uuid.uuid4()),
        "role": "developer",
        "type": "access",
        "exp": int((datetime.now(UTC) - timedelta(minutes=5)).timestamp()),
    }
    token = jwt.encode(expired_payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token, settings)


def test_refresh_token_digest_is_deterministic_and_unique() -> None:
    settings = Settings(secret_key="unit-test-secret-key")
    raw1, digest1, _ = create_refresh_token(settings)
    raw2, digest2, _ = create_refresh_token(settings)
    assert raw1 != raw2
    assert digest1 != digest2
    assert hash_token(raw1) == digest1
