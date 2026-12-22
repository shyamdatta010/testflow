"""Integration tests for Projects (stats/archive/activity), Suites, Cases, and CSV I/O."""

from __future__ import annotations

import uuid

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.execution import TestRun


async def _register_and_login(
    client: AsyncClient,
    *,
    email: str,
    full_name: str = "QA Engineer",
    role: str = "tester",
) -> tuple[str, dict[str, object]]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass1",
            "full_name": full_name,
            "role": role,
        },
    )
    assert reg.status_code == 201, reg.text
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass1"},
    )
    assert login.status_code == 200, login.text
    return str(login.json()["access_token"]), reg.json()


async def test_project_stats_archive_members_and_activity(client: AsyncClient) -> None:
    owner_token, owner = await _register_and_login(
        client, email="powner@testflow.org", full_name="Owner One"
    )
    _dev_token, dev = await _register_and_login(
        client, email="pdev@testflow.org", full_name="Dev Two", role="developer"
    )
    headers = {"Authorization": f"Bearer {owner_token}"}

    proj_res = await client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": "Storefront",
            "key": "SHOP",
            "description": "Main app",
            "base_url": "https://shop.example.org",
        },
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    # Assign member
    mem_res = await client.post(
        f"/api/v1/projects/{project_id}/members",
        headers=headers,
        json={"user_id": dev["id"], "project_role": "developer"},
    )
    assert mem_res.status_code == 201

    members = await client.get(f"/api/v1/projects/{project_id}/members", headers=headers)
    assert members.status_code == 200
    assert len(members.json()) == 2
    assert any(
        m["email"] == "pdev@testflow.org" and m["full_name"] == "Dev Two" for m in members.json()
    )

    # Stats & archive
    stats = await client.get(f"/api/v1/projects/{project_id}/stats", headers=headers)
    assert stats.status_code == 200
    assert stats.json()["member_count"] == 2
    assert stats.json()["total_cases"] == 0

    archived = await client.post(f"/api/v1/projects/{project_id}/archive", headers=headers)
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"

    # Activity contains project events
    act = await client.get(f"/api/v1/projects/{project_id}/activity", headers=headers)
    assert act.status_code == 200
    actions = [item["action"] for item in act.json()]
    assert "project.created" in actions
    assert "project.archived" in actions
    assert owner["id"]


async def test_suites_cases_duplicate_filter_sort_and_history(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    token, owner = await _register_and_login(client, email="suiteqa@testflow.org")
    outsider_token, _ = await _register_and_login(client, email="outsider@testflow.org")
    headers = {"Authorization": f"Bearer {token}"}
    outsider_headers = {"Authorization": f"Bearer {outsider_token}"}

    project_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "Portal", "key": "PORT", "base_url": "https://portal.example.org"},
        )
    ).json()["id"]

    # Create suite & reject duplicate name
    s_res = await client.post(
        f"/api/v1/projects/{project_id}/suites",
        headers=headers,
        json={"name": "Smoke Suite", "description": "Critical checks"},
    )
    assert s_res.status_code == 201
    suite_id = s_res.json()["id"]

    dup_suite = await client.post(
        f"/api/v1/projects/{project_id}/suites",
        headers=headers,
        json={"name": "smoke suite"},
    )
    assert dup_suite.status_code == 409

    # Insert one historical run to verify suite execution history
    db_session.add(
        TestRun(
            project_id=uuid.UUID(project_id),
            suite_id=uuid.UUID(suite_id),
            name="Smoke Nightly",
            environment_url="https://portal.example.org",
            status="completed",
            total_count=2,
            passed_count=2,
            triggered_by=uuid.UUID(str(owner["id"])),
        )
    )
    await db_session.commit()

    runs = await client.get(f"/api/v1/suites/{suite_id}/runs", headers=headers)
    assert runs.status_code == 200
    assert runs.json()[0]["name"] == "Smoke Nightly"

    # Create automated & manual test cases with steps
    c1 = await client.post(
        f"/api/v1/projects/{project_id}/test-cases",
        headers=headers,
        json={
            "suite_id": suite_id,
            "title": "Login succeeds",
            "type": "web",
            "category": "smoke",
            "execution_type": "automated",
            "priority": "critical",
            "preconditions": "Valid user exists",
            "expected_result": "Redirects to dashboard",
            "steps": [
                {"step_order": 1, "action": "goto", "input_value": "/login"},
                {"step_order": 2, "action": "click", "selector": "button[type=submit]"},
            ],
        },
    )
    assert c1.status_code == 201
    assert c1.json()["code"] == "PORT-TC-001"
    assert len(c1.json()["steps"]) == 2
    case1_id = c1.json()["id"]

    c2 = await client.post(
        f"/api/v1/projects/{project_id}/test-cases",
        headers=headers,
        json={
            "title": "Accessibility manual check",
            "type": "manual",
            "category": "regression",
            "execution_type": "manual",
            "priority": "low",
        },
    )
    assert c2.status_code == 201
    assert c2.json()["code"] == "PORT-TC-002"

    # Duplicate copies steps & gets unique code
    dup = await client.post(f"/api/v1/test-cases/{case1_id}/duplicate", headers=headers)
    assert dup.status_code == 201
    assert dup.json()["code"] == "PORT-TC-003"
    assert dup.json()["status"] == "draft"
    assert len(dup.json()["steps"]) == 2

    # Filter & sort
    filtered = await client.get(
        f"/api/v1/projects/{project_id}/test-cases?category=smoke&execution_type=automated&sort_by=code&sort_dir=asc",
        headers=headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2
    assert filtered.json()["items"][0]["code"] == "PORT-TC-001"

    # Update & atomic step replacement
    upd = await client.patch(
        f"/api/v1/test-cases/{case1_id}",
        headers=headers,
        json={
            "title": "Login succeeds (updated)",
            "steps": [{"step_order": 1, "action": "assert_visible", "selector": "#home"}],
        },
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Login succeeds (updated)"
    assert len(upd.json()["steps"]) == 1

    # Outsider blocked
    assert (
        await client.get(f"/api/v1/projects/{project_id}/test-cases", headers=outsider_headers)
    ).status_code == 403
    assert (
        await client.delete(f"/api/v1/test-cases/{case1_id}", headers=outsider_headers)
    ).status_code == 403

    # Delete succeeds for member
    assert (
        await client.delete(f"/api/v1/test-cases/{dup.json()['id']}", headers=headers)
    ).status_code == 204


async def test_csv_import_export_and_formula_neutralization(client: AsyncClient) -> None:
    token, _ = await _register_and_login(client, email="csvqa@testflow.org")
    headers = {"Authorization": f"Bearer {token}"}

    project_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "CSV App", "key": "CSVA", "base_url": "https://csv.example.org"},
        )
    ).json()["id"]

    sample_csv = "\n".join(
        [
            "title,suite,type,category,execution_type,priority,status,"
            "tags,preconditions,expected_result,steps",
            "=SUM(1+1) Evil title,Imported Suite,api,integration,automated,high,active,"
            "api;auth,Ready,Returns 200,goto::/health:",
            ",Imported Suite,web,smoke,automated,medium,active,,,,",
            "Bad type row,Imported Suite,invalid,smoke,automated,medium,active,,,,",
        ]
    )

    imp = await client.post(
        f"/api/v1/projects/{project_id}/test-cases/import-csv",
        headers={**headers, "Content-Type": "text/plain"},
        content=sample_csv,
    )
    assert imp.status_code == 200, imp.text
    body = imp.json()
    assert body["imported_count"] == 1
    assert body["failed_count"] == 2
    assert body["created_codes"] == ["CSVA-TC-001"]

    exp = await client.get(
        f"/api/v1/projects/{project_id}/test-cases/export.csv",
        headers=headers,
    )
    assert exp.status_code == 200
    # Formula prefix neutralized with leading single quote
    assert "'=SUM(1+1) Evil title" in exp.text
    assert "Imported Suite" in exp.text
