"""Unit and integration tests for the Gemini AI Test Case Generator using mocked providers."""

from __future__ import annotations

import json
import uuid

import pytest
from httpx import AsyncClient

from app.api.deps import get_ai_generator, get_ai_rate_limiter
from app.core.config import get_settings
from app.main import app
from app.schemas.ai import AIGeneratedBatch, AIGenerateRequest
from app.services.ai_adapter import (
    AIMalformedOutputError,
    AIRateLimitedError,
    _parse_and_validate_output,
)
from app.services.ai_rate_limiter import SlidingWindowRateLimiter


def _sample_batch_dict() -> dict[str, object]:
    return {
        "test_cases": [
            {
                "title": "Valid password inside length range (EP valid)",
                "description": "Accepts 12-char password containing mixed case and digit.",
                "preconditions": "User is on /register",
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Enter valid password",
                        "input_data": "SecurePass99",
                        "expected_outcome": "Field accepts input without error",
                    }
                ],
                "input_data": "password='SecurePass99'",
                "expected_result": "Registration proceeds with HTTP 201",
                "priority": "high",
                "category": "smoke",
                "scenario_type": "positive",
                "technique": "equivalence_partitioning",
                "analysis_note": "Valid partition: 8 <= len <= 32",
            },
            {
                "title": "Reject 7-character password (BVA min-1)",
                "description": "Rejects password just below minimum boundary length.",
                "preconditions": "User is on /register",
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Submit 7-character password",
                        "input_data": "Abc1234",
                        "expected_outcome": "Inline validation error shown",
                    }
                ],
                "input_data": "password='Abc1234' (len=7)",
                "expected_result": "Returns 422 validation error",
                "priority": "high",
                "category": "functional",
                "scenario_type": "boundary",
                "technique": "boundary_value_analysis",
                "analysis_note": "Boundary min-1 = 7 chars",
            },
            {
                "title": "Reject empty password field",
                "description": "Submitting empty password fails validation.",
                "preconditions": "User is on /register",
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Leave password blank and submit",
                        "input_data": "",
                        "expected_outcome": "Required field error displayed",
                    }
                ],
                "input_data": "password=''",
                "expected_result": "Returns 422 validation error",
                "priority": "medium",
                "category": "functional",
                "scenario_type": "negative",
                "technique": "equivalence_partitioning",
                "analysis_note": "Invalid empty partition",
            },
            {
                "title": "Handle Unicode emoji characters at max length",
                "description": "Checks UTF-8 handling at the 32-character boundary.",
                "preconditions": "User is on /register",
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Submit password containing Unicode chars",
                        "input_data": "Pass1234🔐" * 3,
                        "expected_outcome": "System safely hashes or rejects cleanly",
                    }
                ],
                "input_data": "30-codepoint Unicode password",
                "expected_result": "No 500 server error",
                "priority": "low",
                "category": "regression",
                "scenario_type": "edge_case",
                "technique": "boundary_value_analysis",
                "analysis_note": "Multi-byte UTF-8 edge case",
            },
        ]
    }


def test_output_parser_rejects_malformed_responses() -> None:
    with pytest.raises(AIMalformedOutputError):
        _parse_and_validate_output("")
    with pytest.raises(AIMalformedOutputError):
        _parse_and_validate_output("not valid json {")
    with pytest.raises(AIMalformedOutputError):
        _parse_and_validate_output(json.dumps({"wrong_key": []}))
    with pytest.raises(AIMalformedOutputError):
        _parse_and_validate_output(
            json.dumps(
                {
                    "test_cases": [
                        {
                            "title": "Missing steps & bad priority",
                            "description": "Bad schema",
                            "expected_result": "Fail",
                            "priority": "super-urgent",
                            "steps": [],
                        }
                    ]
                }
            )
        )

    valid = _parse_and_validate_output(json.dumps(_sample_batch_dict()))
    assert len(valid.test_cases) == 4
    assert {c.scenario_type for c in valid.test_cases} == {
        "positive",
        "negative",
        "boundary",
        "edge_case",
    }


def test_sliding_window_rate_limiter() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.check_and_record("u1") == (True, 0)
    assert limiter.check_and_record("u1") == (True, 0)
    allowed, retry = limiter.check_and_record("u1")
    assert allowed is False
    assert retry >= 1
    assert limiter.check_and_record("u2") == (True, 0)


async def test_ai_unconfigured_graceful_fallback(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", None)

    status_res = (await client.get("/api/v1/ai/status")).json()
    assert status_res["configured"] is False
    assert "api_key" not in status_res

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "noai@testflow.org",
            "password": "StrongPass1",
            "full_name": "No AI User",
            "role": "tester",
        },
    )
    token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "noai@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    project_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={
                "name": "Core Still Works",
                "key": "CORE",
                "base_url": "http://127.0.0.1:8000",
            },
        )
    ).json()["id"]

    # Honest 503 when key is missing, and failed job logged
    gen = await client.post(
        f"/api/v1/projects/{project_id}/ai/generate-test-cases",
        headers=headers,
        json={
            "input_type": "user_story",
            "content": "As a user I want to register with a password between 8 and 32 characters.",
        },
    )
    assert gen.status_code == 503

    # Manual test case creation remains 100% functional without AI!
    manual = await client.post(
        f"/api/v1/projects/{project_id}/test-cases",
        headers=headers,
        json={"title": "Manual fallback case", "type": "manual", "execution_type": "manual"},
    )
    assert manual.status_code == 201

    jobs = (await client.get(f"/api/v1/projects/{project_id}/ai/jobs", headers=headers)).json()
    assert len(jobs) == 1
    assert jobs[0]["status"] == "failed"


async def test_ai_mocked_generate_edit_approve_errors_and_rate_limit(
    client: AsyncClient,
) -> None:
    mode = {"value": "ok"}

    class FakeGenerator:
        async def generate(self, request: AIGenerateRequest) -> AIGeneratedBatch:  # noqa: ARG002
            if mode["value"] == "malformed":
                raise AIMalformedOutputError("Malformed JSON returned by model.")
            if mode["value"] == "provider_429":
                raise AIRateLimitedError("Upstream quota reached.")
            return AIGeneratedBatch.model_validate(_sample_batch_dict())

    limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=60)
    app.dependency_overrides[get_ai_generator] = lambda: FakeGenerator()
    app.dependency_overrides[get_ai_rate_limiter] = lambda: limiter
    try:
        for email, name in [
            ("aiowner@testflow.org", "AI Owner"),
            ("aioutsider@testflow.org", "AI Outsider"),
        ]:
            await client.post(
                "/api/v1/auth/register",
                json={
                    "email": email,
                    "password": "StrongPass1",
                    "full_name": name,
                    "role": "tester",
                },
            )
        token = (
            await client.post(
                "/api/v1/auth/login",
                json={"email": "aiowner@testflow.org", "password": "StrongPass1"},
            )
        ).json()["access_token"]
        out_token = (
            await client.post(
                "/api/v1/auth/login",
                json={"email": "aioutsider@testflow.org", "password": "StrongPass1"},
            )
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        outsider_headers = {"Authorization": f"Bearer {out_token}"}

        project_id = (
            await client.post(
                "/api/v1/projects",
                headers=headers,
                json={"name": "AI Lab", "key": "AILB", "base_url": "http://127.0.0.1:8000"},
            )
        ).json()["id"]

        # 1. Valid mocked generation
        gen_ok = await client.post(
            f"/api/v1/projects/{project_id}/ai/generate-test-cases",
            headers=headers,
            json={
                "input_type": "api_spec",
                "content": "POST /register requires password 8..32 chars with digit and uppercase.",
                "scenario_types": ["positive", "negative", "boundary", "edge_case"],
                "techniques": ["equivalence_partitioning", "boundary_value_analysis"],
                "max_cases": 4,
            },
        )
        assert gen_ok.status_code == 201
        job = gen_ok.json()
        assert job["generated_count"] == 4
        assert job["accepted_count"] == 0

        # Outsider blocked from reading AI job list
        assert (
            await client.get(f"/api/v1/projects/{project_id}/ai/jobs", headers=outsider_headers)
        ).status_code == 403

        # Accept 2 edited drafts -> MUST save as source=ai_generated, type=manual, status=draft
        approved = job["drafts_json"][:2]
        approved[0]["title"] = "Edited: Valid password length accepted"
        acc = await client.post(
            f"/api/v1/ai/jobs/{job['id']}/accept",
            headers=headers,
            json={"suite_id": None, "approved_cases": approved},
        )
        assert acc.status_code == 201
        assert acc.json()["accepted_count"] == 2

        saved_cases = (
            await client.get(f"/api/v1/projects/{project_id}/test-cases", headers=headers)
        ).json()["items"]
        assert len(saved_cases) == 2
        for tc in saved_cases:
            assert tc["source"] == "ai_generated"
            assert tc["type"] == "manual"
            assert tc["execution_type"] == "manual"
            assert tc["status"] == "draft"

        # 2. Malformed AI response rejected with 502
        mode["value"] = "malformed"
        bad = await client.post(
            f"/api/v1/projects/{project_id}/ai/generate-test-cases",
            headers=headers,
            json={
                "input_type": "acceptance_criteria",
                "content": "Password must be at least 8 chars.",
            },
        )
        assert bad.status_code == 502

        # 3. Upstream rate limit mapped to 429
        mode["value"] = "provider_429"
        rl_up = await client.post(
            f"/api/v1/projects/{project_id}/ai/generate-test-cases",
            headers=headers,
            json={"input_type": "feature_description", "content": "Password reset flow with OTP."},
        )
        assert rl_up.status_code == 429

        # 4. Local per-user sliding window limiter blocks 4th request with 429 + Retry-After
        mode["value"] = "ok"
        rl_local = await client.post(
            f"/api/v1/projects/{project_id}/ai/generate-test-cases",
            headers=headers,
            json={"input_type": "feature_description", "content": "Password reset flow with OTP."},
        )
        assert rl_local.status_code == 429
        assert "retry-after" in rl_local.headers

        # 5. Missing job ID returns 404
        assert (
            await client.post(
                f"/api/v1/ai/jobs/{uuid.uuid4()}/accept",
                headers=headers,
                json={"approved_cases": approved},
            )
        ).status_code == 404
    finally:
        app.dependency_overrides.pop(get_ai_generator, None)
        app.dependency_overrides.pop(get_ai_rate_limiter, None)
