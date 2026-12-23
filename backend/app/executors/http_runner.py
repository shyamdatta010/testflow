"""Shared safe HTTP execution & assertion engine for API Testing and ApiTestExecutor."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.executors.base import ALLOWED_HTTP_METHODS
from app.executors.event_stream import scrub_sensitive_text
from app.executors.url_guard import UnsafeTargetURLError, URLGuard

MAX_RESPONSE_BYTES = 1024 * 1024  # 1 MiB response size cap
MAX_BODY_PREVIEW_CHARS = 32_000
_SENSITIVE_HEADERS = frozenset({"authorization", "cookie", "set-cookie", "x-api-key"})


def sanitize_headers(headers: dict[str, str]) -> dict[str, str]:
    """Redact credentials/cookies before persisting or logging HTTP headers."""
    return {k: "[REDACTED]" if k.lower() in _SENSITIVE_HEADERS else v for k, v in headers.items()}


def extract_json_key(payload: Any, dotted_path: str) -> tuple[bool, Any]:
    """Traverse a dotted JSON path safely (e.g. 'user.profile.email')."""
    current = payload
    for part in dotted_path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return False, None
    return True, current


def apply_auth_headers(
    headers: dict[str, str],
    auth_config: dict[str, Any] | None,
) -> dict[str, str]:
    """Apply Bearer token or API Key auth headers without mutating caller input."""
    merged = dict(headers)
    if not auth_config:
        return merged
    auth_type = str(auth_config.get("type", "none")).lower()
    if auth_type == "bearer":
        token = str(auth_config.get("token", "")).strip()
        if token:
            merged["Authorization"] = f"Bearer {token}"
    elif auth_type == "api_key":
        key_name = str(auth_config.get("header_name") or "X-API-Key").strip()
        key_value = str(auth_config.get("value", "")).strip()
        if key_name and key_value:
            merged[key_name] = key_value
    return merged


@dataclass
class HttpRunResult:
    ok: bool
    status_code: int | None
    duration_ms: int
    size_bytes: int
    truncated: bool
    content_type: str
    response_headers: dict[str, str]
    body_text: str
    formatted_json: Any | None
    assertions: list[dict[str, Any]] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    error_message: str | None = None
    target_url: str = ""


def evaluate_assertions(
    *,
    status_code: int,
    elapsed_ms: int,
    content_type: str,
    body_text: str,
    parsed_json: Any,
    assertions: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Evaluate expected status, latency, JSON key existence/value, body, and content type."""
    checks: list[dict[str, Any]] = []
    failures: list[str] = []

    if not assertions:
        passed = 200 <= status_code < 400
        checks.append(
            {
                "field": "status_code",
                "operator": "range",
                "expected": "200..399",
                "actual": status_code,
                "passed": passed,
            }
        )
        if not passed:
            failures.append(f"Expected 2xx/3xx status, got {status_code}.")
        return checks, failures

    for rule in assertions:
        field_name = str(rule.get("field", "status_code"))
        operator = str(rule.get("operator", "eq"))
        expected = rule.get("expected")
        ok = False
        actual_val: Any = None

        if field_name == "status_code":
            actual_val = status_code
            if operator == "eq":
                ok = str(status_code) == str(expected)
            elif operator == "lt":
                ok = float(status_code) < float(str(expected))
        elif field_name == "response_time_ms":
            actual_val = elapsed_ms
            if operator == "lt":
                ok = elapsed_ms < float(str(expected))
            elif operator == "eq":
                ok = elapsed_ms == int(str(expected))
        elif field_name == "content_type":
            actual_val = content_type
            if operator == "eq":
                ok = content_type.lower() == str(expected).lower()
            else:
                ok = str(expected).lower() in content_type.lower()
        elif field_name == "body_contains":
            actual_val = body_text[:300]
            ok = str(expected) in body_text
        elif field_name == "json_key":
            path_key = str(expected if operator == "exists" else rule.get("key") or expected or "")
            found, val = extract_json_key(parsed_json, path_key)
            actual_val = val if found else "<missing>"
            target_val = str(rule.get("value", expected))
            if operator == "exists":
                ok = found
            elif operator == "eq":
                ok = found and str(val) == target_val
            elif operator == "contains":
                ok = found and target_val in str(val)

        checks.append(
            {
                "field": field_name,
                "operator": operator,
                "expected": expected,
                "value": rule.get("value"),
                "actual": actual_val,
                "passed": ok,
            }
        )
        if not ok:
            failures.append(
                f"Assertion failed on {field_name} "
                f"({operator} {expected!r}; actual={actual_val!r})."
            )

    return checks, failures


async def execute_safe_http_request(
    *,
    method: str,
    base_url: str,
    raw_url: str,
    params: dict[str, Any] | None,
    headers: dict[str, str] | None,
    auth_config: dict[str, Any] | None,
    json_body: Any | None,
    assertions: list[dict[str, Any]] | None,
    timeout_seconds: int,
    guard: URLGuard,
    max_response_bytes: int = MAX_RESPONSE_BYTES,
) -> HttpRunResult:
    """Execute one SSRF-guarded HTTP request with timeout & response size limits."""
    upper_method = method.upper()
    if upper_method not in ALLOWED_HTTP_METHODS:
        return HttpRunResult(
            ok=False,
            status_code=None,
            duration_ms=0,
            size_bytes=0,
            truncated=False,
            content_type="",
            response_headers={},
            body_text="",
            formatted_json=None,
            error_message=f"Unsupported HTTP method '{upper_method}'.",
        )

    try:
        target_url = guard.resolve_and_validate(base_url=base_url, raw_path_or_url=raw_url)
    except UnsafeTargetURLError as exc:
        return HttpRunResult(
            ok=False,
            status_code=None,
            duration_ms=0,
            size_bytes=0,
            truncated=False,
            content_type="",
            response_headers={},
            body_text="",
            formatted_json=None,
            error_message=str(exc),
        )

    final_headers = apply_auth_headers(headers or {}, auth_config)
    started = time.perf_counter()

    try:
        async with (
            httpx.AsyncClient(
                trust_env=False,
                timeout=httpx.Timeout(timeout_seconds),
                follow_redirects=False,
            ) as client,
            client.stream(
                method=upper_method,
                url=target_url,
                headers=final_headers,
                params=params or None,
                json=json_body
                if json_body is not None and upper_method not in {"GET", "HEAD"}
                else None,
            ) as response,
        ):
            chunks: list[bytes] = []
            total_bytes = 0
            truncated = False
            async for chunk in response.aiter_bytes():
                total_bytes += len(chunk)
                if total_bytes > max_response_bytes:
                    allowed = max_response_bytes - (total_bytes - len(chunk))
                    if allowed > 0:
                        chunks.append(chunk[:allowed])
                    truncated = True
                    break
                chunks.append(chunk)

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            raw_bytes = b"".join(chunks)
            body_text = raw_bytes.decode("utf-8", errors="replace")
            content_type = response.headers.get("content-type", "")
            safe_headers = sanitize_headers(dict(response.headers))
            parsed_json: Any = None
            if not truncated:
                try:
                    parsed_json = json.loads(body_text)
                except ValueError:
                    parsed_json = None

            checks, failures = evaluate_assertions(
                status_code=response.status_code,
                elapsed_ms=elapsed_ms,
                content_type=content_type,
                body_text=body_text,
                parsed_json=parsed_json,
                assertions=list(assertions or []),
            )
            return HttpRunResult(
                ok=len(failures) == 0,
                status_code=response.status_code,
                duration_ms=elapsed_ms,
                size_bytes=min(total_bytes, max_response_bytes) if truncated else total_bytes,
                truncated=truncated,
                content_type=content_type,
                response_headers=safe_headers,
                body_text=body_text[:MAX_BODY_PREVIEW_CHARS],
                formatted_json=parsed_json,
                assertions=checks,
                failures=failures,
                error_message="; ".join(failures) if failures else None,
                target_url=target_url,
            )
    except httpx.TimeoutException:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return HttpRunResult(
            ok=False,
            status_code=None,
            duration_ms=elapsed_ms,
            size_bytes=0,
            truncated=False,
            content_type="",
            response_headers={},
            body_text="",
            formatted_json=None,
            error_message=(
                f"Request to {scrub_sensitive_text(target_url)} timed out after {timeout_seconds}s."
            ),
            target_url=target_url,
        )
    except httpx.HTTPError as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return HttpRunResult(
            ok=False,
            status_code=None,
            duration_ms=elapsed_ms,
            size_bytes=0,
            truncated=False,
            content_type="",
            response_headers={},
            body_text="",
            formatted_json=None,
            error_message=f"HTTP client error: {scrub_sensitive_text(str(exc))}",
            target_url=target_url,
        )
