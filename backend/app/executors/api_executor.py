"""Declarative HTTP API test executor reusing TestFlow's shared safe HTTP runner."""

from __future__ import annotations

import json
from typing import Any

from app.executors.base import (
    ArtifactPayload,
    ExecutionContext,
    ExecutionOutcome,
    TestExecutor,
)
from app.executors.http_runner import execute_safe_http_request, sanitize_headers
from app.executors.url_guard import URLGuard
from app.models.testing import TestCase


class ApiTestExecutor(TestExecutor):
    """Executes declarative API request configs and evaluates validated assertions."""

    def supports(self, case_type: str) -> bool:
        return case_type == "api"

    async def execute(
        self,
        test_case: TestCase,
        ctx: ExecutionContext,
        guard: URLGuard,
    ) -> ExecutionOutcome:
        config: dict[str, Any] = test_case.request_config or {}
        method = str(config.get("method", "GET")).upper()
        raw_path = str(config.get("path") or config.get("url") or "")
        headers = {str(k): str(v) for k, v in (config.get("headers") or {}).items()}
        params = dict(config.get("params") or {})
        auth_config = config.get("auth") if isinstance(config.get("auth"), dict) else None
        json_body = config.get("body")
        assertions = list(config.get("assertions") or [])

        res = await execute_safe_http_request(
            method=method,
            base_url=ctx.base_url,
            raw_url=raw_path,
            params=params,
            headers=headers,
            auth_config=auth_config,
            json_body=json_body,
            assertions=assertions,
            timeout_seconds=ctx.step_timeout_seconds,
            guard=guard,
        )

        if res.status_code is None:
            return ExecutionOutcome(
                status="error",
                duration_ms=res.duration_ms,
                expected_summary=test_case.expected_result or "Valid reachable HTTP endpoint",
                actual_summary=res.error_message or "Request error",
                error_message=res.error_message,
            )

        log_doc = {
            "request": {
                "method": method,
                "url": res.target_url,
                "headers": sanitize_headers(headers),
            },
            "response": {
                "status_code": res.status_code,
                "content_type": res.content_type,
                "duration_ms": res.duration_ms,
                "size_bytes": res.size_bytes,
                "truncated": res.truncated,
                "headers": res.response_headers,
                "body_preview": res.body_text[:4000],
            },
            "assertions": res.assertions,
        }
        raw_log = json.dumps(log_doc, indent=2).encode("utf-8")[: ctx.max_artifact_bytes]
        passed_n = sum(1 for a in res.assertions if a.get("passed"))

        return ExecutionOutcome(
            status="passed" if res.ok else "failed",
            duration_ms=res.duration_ms,
            expected_summary=test_case.expected_result or "All API assertions pass",
            actual_summary=(
                f"HTTP {res.status_code} ({res.size_bytes}B) in {res.duration_ms}ms "
                f"({passed_n}/{len(res.assertions)} assertions passed)"
            ),
            error_message=res.error_message,
            actual_output={
                "status_code": res.status_code,
                "size_bytes": res.size_bytes,
                "content_type": res.content_type,
                "assertions": res.assertions,
            },
            artifacts=[
                ArtifactPayload(
                    artifact_type="api_response",
                    filename_suffix=".json",
                    mime_type="application/json",
                    content=raw_log,
                )
            ],
        )
