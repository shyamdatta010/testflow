"""Regression tests for Second Independent Security Audit (SEC-201 through SEC-204)."""

from __future__ import annotations

import socket

import pytest
from httpx import AsyncClient

from app.executors.http_runner import execute_safe_http_request
from app.executors.url_guard import UnsafeTargetURLError, URLGuard


def test_sec_201_url_guard_blocks_metadata_ipv4_mapped_and_dns_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local_guard = URLGuard(allow_local_targets=True)
    strict_guard = URLGuard(allow_local_targets=False)

    # Even with ALLOW_LOCAL_TARGETS=true, cloud metadata & IPv4-mapped metadata MUST be blocked.
    for target in (
        "http://169.254.169.254/latest/meta-data/",
        "http://169.254.170.2/v2/credentials",
        "http://[::ffff:169.254.169.254]/latest/meta-data/",
        "http://[fd00:ec2::254]/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://metadata.goog/",
    ):
        with pytest.raises(UnsafeTargetURLError):
            local_guard.validate(target)

    # Local dev/demo targets still permitted when allow_local_targets=True
    assert local_guard.validate("http://127.0.0.1:8000/health") == "http://127.0.0.1:8000/health"
    assert local_guard.validate("http://localhost:8001/") == "http://localhost:8001/"

    # Strict mode blocks loopback, IPv4-mapped loopback, RFC1918, unspecified & multicast
    for target in (
        "http://127.0.0.1:8000/",
        "http://[::ffff:127.0.0.1]:8000/",
        "http://10.0.0.5/",
        "http://0.0.0.0/",
        "http://224.0.0.1/",
        "http://localhost/",
    ):
        with pytest.raises(UnsafeTargetURLError):
            strict_guard.validate(target)

    # DNS resolving to metadata IP is blocked even when allow_local_targets=True
    def fake_metadata_dns(*_args: object, **_kwargs: object) -> list[tuple[object, ...]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", 0))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_metadata_dns)
    with pytest.raises(UnsafeTargetURLError):
        local_guard.validate("http://evil-rebind.example.com/")

    # DNS resolution failure fails closed when allow_local_targets=False
    def fake_dns_error(*_args: object, **_kwargs: object) -> list[tuple[object, ...]]:
        raise socket.gaierror("NXDOMAIN")

    monkeypatch.setattr(socket, "getaddrinfo", fake_dns_error)
    with pytest.raises(UnsafeTargetURLError):
        strict_guard.validate("http://unresolvable.example.invalid/")


async def test_sec_202_csrf_referer_fallback_rejects_foreign_cookie_refresh(
    client: AsyncClient,
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "csrf2@testflow.org",
            "password": "StrongPass1",
            "full_name": "CSRF User",
            "role": "tester",
        },
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "csrf2@testflow.org", "password": "StrongPass1"},
    )
    assert login.status_code == 200
    client.cookies.update(login.cookies)
    try:
        # Missing Origin, untrusted Referer -> 403 CSRF rejection
        bad = await client.post(
            "/api/v1/auth/refresh",
            headers={"Referer": "https://evil.example.com/steal"},
        )
        assert bad.status_code == 403

        # Trusted Referer -> succeeds
        ok = await client.post(
            "/api/v1/auth/refresh",
            headers={"Referer": "http://localhost:5173/dashboard"},
        )
        assert ok.status_code == 200
    finally:
        client.cookies.clear()


async def test_sec_204_http_runner_blocks_metadata_and_redacts_errors() -> None:
    guard = URLGuard(allow_local_targets=True)
    res = await execute_safe_http_request(
        method="GET",
        base_url="http://127.0.0.1:8000",
        raw_url="http://[::ffff:169.254.169.254]/latest/meta-data/",
        params=None,
        headers=None,
        auth_config=None,
        json_body=None,
        assertions=None,
        timeout_seconds=3,
        guard=guard,
    )
    assert res.ok is False
    assert res.error_message and "metadata" in res.error_message.lower()
