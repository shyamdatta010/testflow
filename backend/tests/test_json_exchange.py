"""Comprehensive tests for versioned JSON & CSV test case import/export (QA-BUG-007, FR-016)."""

from __future__ import annotations

import json

from httpx import AsyncClient

from app.services.test_case_exchange import MAX_IMPORT_BYTES


async def _register_login(
    client: AsyncClient, email: str, password: str, name: str, role: str
) -> tuple[dict[str, str], str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": name, "role": role},
    )
    assert reg.status_code == 201, reg.text
    uid = reg.json()["id"]
    tok = (
        await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    ).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}, uid


async def test_json_templates_and_full_round_trip_with_secret_scrubbing(
    client: AsyncClient,
) -> None:
    """Validates templates, single/suite/bulk/project export, secret scrubbing, and round-trip."""
    owner_hdr, _ = await _register_login(
        client, "jx.owner@example.com", "StrongPass1!", "Owner", "tester"
    )
    viewer_hdr, viewer_id = await _register_login(
        client, "jx.viewer@example.com", "StrongPass1!", "Viewer", "viewer"
    )

    # Downloadable JSON & CSV templates (no secrets, covers manual/api/web)
    tpl_json = await client.get("/api/v1/test-cases/templates/json")
    assert tpl_json.status_code == 200
    tpl = tpl_json.json()
    assert tpl["schema_version"] == "1.0"
    assert {c["type"] for c in tpl["test_cases"]} == {"manual", "api", "web"}
    tpl_csv = await client.get("/api/v1/test-cases/templates/csv")
    assert tpl_csv.status_code == 200
    assert "title" in tpl_csv.text

    proj_a = (
        await client.post(
            "/api/v1/projects",
            headers=owner_hdr,
            json={"name": "Exchange A", "key": "EXA", "base_url": "http://127.0.0.1:8001"},
        )
    ).json()
    proj_b = (
        await client.post(
            "/api/v1/projects",
            headers=owner_hdr,
            json={"name": "Exchange B", "key": "EXB", "base_url": "http://127.0.0.1:8001"},
        )
    ).json()
    pa_id, pb_id = proj_a["id"], proj_b["id"]

    # Assign viewer to Project A only
    await client.post(
        f"/api/v1/projects/{pa_id}/members",
        headers=owner_hdr,
        json={"user_id": viewer_id, "project_role": "viewer"},
    )

    suite = (
        await client.post(
            f"/api/v1/projects/{pa_id}/suites",
            headers=owner_hdr,
            json={"name": "API & Web Suite"},
        )
    ).json()

    # Create API case containing secret headers & tokens (must be scrubbed on export!)
    api_case = (
        await client.post(
            f"/api/v1/projects/{pa_id}/test-cases",
            headers=owner_hdr,
            json={
                "suite_id": suite["id"],
                "title": "Secret API check",
                "type": "api",
                "category": "smoke",
                "execution_type": "automated",
                "priority": "critical",
                "tags": ["api", "smoke"],
                "request_config": {
                    "method": "GET",
                    "path": "/health",
                    "headers": {
                        "Accept": "application/json",
                        "Authorization": "Bearer super-secret-jwt-token-99999",
                        "X-API-Key": "live-key-abc",
                    },
                    "auth_config": {"type": "bearer", "token": "should-never-export"},
                    "timeout_seconds": 12,
                    "assertions": [{"type": "status_code", "expected": 200}],
                },
            },
        )
    ).json()

    web_case = (
        await client.post(
            f"/api/v1/projects/{pa_id}/test-cases",
            headers=owner_hdr,
            json={
                "suite_id": suite["id"],
                "title": "Login page renders",
                "type": "web",
                "category": "regression",
                "execution_type": "automated",
                "priority": "high",
                "steps": [
                    {
                        "step_order": 1,
                        "action": "goto",
                        "input_value": "/login",
                        "timeout_ms": 8000,
                    },
                    {
                        "step_order": 2,
                        "action": "assert_visible",
                        "selector": "#submit",
                        "timeout_ms": 4000,
                    },
                ],
            },
        )
    ).json()

    # Single export
    single = await client.get(f"/api/v1/test-cases/{api_case['id']}/export.json", headers=owner_hdr)
    assert single.status_code == 200
    single_txt = single.text
    assert single.json()["scope"] == "single"
    assert "super-secret-jwt-token-99999" not in single_txt
    assert "live-key-abc" not in single_txt
    assert "should-never-export" not in single_txt
    assert (
        single.json()["test_cases"][0]["request_config"]["headers"]["Authorization"] == "[REDACTED]"
    )

    # Suite export
    suite_exp = await client.get(f"/api/v1/suites/{suite['id']}/export.json", headers=owner_hdr)
    assert suite_exp.status_code == 200
    assert suite_exp.json()["scope"] == "suite"
    assert suite_exp.json()["test_case_count"] == 2

    # Bulk export (selected IDs)
    bulk_exp = await client.post(
        f"/api/v1/projects/{pa_id}/test-cases/export-bulk.json",
        headers=owner_hdr,
        json={"test_case_ids": [api_case["id"], web_case["id"]]},
    )
    assert bulk_exp.status_code == 200
    assert bulk_exp.json()["scope"] == "bulk"
    assert bulk_exp.json()["test_case_count"] == 2

    # Viewer MAY export Project A (read-only), MUST get 403 on import & preview & Project B
    assert (
        await client.get(f"/api/v1/projects/{pa_id}/test-cases/export.json", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/projects/{pb_id}/test-cases/export.json", headers=viewer_hdr)
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/projects/{pa_id}/test-cases/import-json/preview",
            headers=viewer_hdr,
            content=json.dumps(tpl),
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/projects/{pa_id}/test-cases/import-json",
            headers=viewer_hdr,
            content=json.dumps(tpl),
        )
    ).status_code == 403

    # Full round-trip: import exported Project A bundle into Project B
    proj_a_bundle = (
        await client.get(f"/api/v1/projects/{pa_id}/test-cases/export.json", headers=owner_hdr)
    ).json()
    preview = await client.post(
        f"/api/v1/projects/{pb_id}/test-cases/import-json/preview",
        headers=owner_hdr,
        content=json.dumps(proj_a_bundle),
    )
    assert preview.status_code == 200
    assert preview.json()["valid_count"] == 2
    assert preview.json()["invalid_count"] == 0

    imported = await client.post(
        f"/api/v1/projects/{pb_id}/test-cases/import-json?atomic=true&duplicate_strategy=skip",
        headers=owner_hdr,
        content=json.dumps(proj_a_bundle),
    )
    assert imported.status_code == 200, imported.text
    assert imported.json()["imported_count"] == 2
    assert imported.json()["skipped_count"] == 0

    # Preserved timeouts & steps in Project B!
    pb_cases = (await client.get(f"/api/v1/projects/{pb_id}/test-cases", headers=owner_hdr)).json()[
        "items"
    ]
    web_rt = next(c for c in pb_cases if c["type"] == "web")
    api_rt = next(c for c in pb_cases if c["type"] == "api")
    assert web_rt["steps"][0]["timeout_ms"] == 8000
    assert web_rt["steps"][1]["timeout_ms"] == 4000
    assert api_rt["request_config"]["timeout_seconds"] == 12

    # Duplicate detection (re-importing same bundle skips both!)
    dup_res = await client.post(
        f"/api/v1/projects/{pb_id}/test-cases/import-json?atomic=true&duplicate_strategy=skip",
        headers=owner_hdr,
        content=json.dumps(proj_a_bundle),
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["imported_count"] == 0
    assert dup_res.json()["skipped_count"] == 2

    # Duplicate strategy 'create_new' imports fresh copies
    dup_new = await client.post(
        f"/api/v1/projects/{pb_id}/test-cases/import-json?atomic=true&duplicate_strategy=create_new",
        headers=owner_hdr,
        content=json.dumps(proj_a_bundle),
    )
    assert dup_new.status_code == 200
    assert dup_new.json()["imported_count"] == 2


async def test_json_import_validation_rollback_and_size_limits(client: AsyncClient) -> None:
    """Rejects malformed JSON, wrong schema version, disallowed actions, oversized files,
    and rolls back entire atomic batch when one record is invalid."""
    owner_hdr, _ = await _register_login(
        client, "jx.val@example.com", "StrongPass1!", "Validator", "tester"
    )
    proj = (
        await client.post(
            "/api/v1/projects",
            headers=owner_hdr,
            json={"name": "Rollback Lab", "key": "RLB", "base_url": "http://127.0.0.1:8001"},
        )
    ).json()
    pid = proj["id"]

    # 1. Malformed JSON
    bad_json = await client.post(
        f"/api/v1/projects/{pid}/test-cases/import-json",
        headers=owner_hdr,
        content="{not valid json",
    )
    assert bad_json.status_code == 400

    # 2. Unsupported schema version
    bad_ver = await client.post(
        f"/api/v1/projects/{pid}/test-cases/import-json",
        headers=owner_hdr,
        content=json.dumps({"schema_version": "9.9", "test_cases": [{"title": "Hi"}]}),
    )
    assert bad_ver.status_code == 400

    # 3. Oversized file (> 2 MiB) rejected with 413
    oversized = " " * (MAX_IMPORT_BYTES + 10)
    too_big = await client.post(
        f"/api/v1/projects/{pid}/test-cases/import-json",
        headers=owner_hdr,
        content=oversized,
    )
    assert too_big.status_code == 413

    # 4. Atomic rollback: 1 valid + 1 disallowed shell action -> 400, ZERO saved!
    mixed_bundle = {
        "schema_version": "1.0",
        "format": "testflow.test_cases",
        "test_cases": [
            {
                "title": "Valid manual case",
                "suite": "RollbackSuite",
                "type": "manual",
                "steps": [],
            },
            {
                "title": "Malicious web case",
                "suite": "RollbackSuite",
                "type": "web",
                "steps": [{"step_order": 1, "action": "exec_shell", "input_value": "rm -rf /"}],
            },
        ],
    }
    atomic_res = await client.post(
        f"/api/v1/projects/{pid}/test-cases/import-json?atomic=true",
        headers=owner_hdr,
        content=json.dumps(mixed_bundle),
    )
    assert atomic_res.status_code == 400
    err_details = atomic_res.json()["error"]["details"]
    assert err_details["imported_count"] == 0
    assert err_details["failed_count"] == 1
    assert "exec_shell" in err_details["errors"][0]["message"]

    # Confirm zero test cases AND zero auto-created suites persisted!
    assert (await client.get(f"/api/v1/projects/{pid}/test-cases", headers=owner_hdr)).json()[
        "total"
    ] == 0
    assert (await client.get(f"/api/v1/projects/{pid}/suites", headers=owner_hdr)).json()[
        "total"
    ] == 0

    # 5. Non-atomic mode saves only the valid item and reports the invalid one
    partial_res = await client.post(
        f"/api/v1/projects/{pid}/test-cases/import-json?atomic=false",
        headers=owner_hdr,
        content=json.dumps(mixed_bundle),
    )
    assert partial_res.status_code == 200
    assert partial_res.json()["imported_count"] == 1
    assert partial_res.json()["failed_count"] == 1

    # 6. Secret warning emitted on preview when raw bearer token is included in payload
    secret_bundle = {
        "schema_version": "1.0",
        "test_cases": [
            {
                "title": "API with leaked token",
                "type": "api",
                "request_config": {
                    "method": "GET",
                    "path": "/api/items",
                    "headers": {"Authorization": "Bearer secret-token-123456"},
                },
            }
        ],
    }
    prev = await client.post(
        f"/api/v1/projects/{pid}/test-cases/import-json/preview",
        headers=owner_hdr,
        content=json.dumps(secret_bundle),
    )
    assert prev.status_code == 200
    assert len(prev.json()["warnings"]) >= 1
