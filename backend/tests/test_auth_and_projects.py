"""Integration tests for Auth, RBAC, profile management, and project isolation."""

from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.enums import UserRole
from app.models.user import User


async def _register(
    client: AsyncClient,
    *,
    email: str,
    password: str = "StrongPass1",
    full_name: str = "Test User",
    role: str = "tester",
) -> dict[str, object]:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "role": role,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()  # type: ignore[no-any-return]


async def _login(client: AsyncClient, *, email: str, password: str = "StrongPass1") -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    body = res.json()
    return str(body["access_token"])


async def test_register_hashes_password_and_hides_hash(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    data = await _register(client, email="alice@testflow.org", full_name="Alice QA")
    assert data["email"] == "alice@testflow.org"
    assert data["role"] == "tester"
    assert "password_hash" not in data

    user = (
        await db_session.execute(select(User).where(User.email == "alice@testflow.org"))
    ).scalar_one()
    assert user.password_hash != "StrongPass1"
    assert user.password_hash.startswith("$argon2")


async def test_register_rejects_duplicate_weak_password_and_admin_escalation(
    client: AsyncClient,
) -> None:
    await _register(client, email="dup@testflow.org")

    dup = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "dup@testflow.org",
            "password": "StrongPass1",
            "full_name": "Duplicate User",
            "role": "tester",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CONFLICT"

    weak = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "weak@testflow.org",
            "password": "short",
            "full_name": "Weak User",
            "role": "tester",
        },
    )
    assert weak.status_code == 422

    admin_attempt = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "evil@testflow.org",
            "password": "StrongPass1",
            "full_name": "Evil User",
            "role": "admin",
        },
    )
    assert admin_attempt.status_code == 422


async def test_login_failures_refresh_rotation_and_logout_revocation(client: AsyncClient) -> None:
    await _register(client, email="bob@testflow.org")

    wrong_pw = await client.post(
        "/api/v1/auth/login",
        json={"email": "bob@testflow.org", "password": "WrongPassword9"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.json()["error"]["message"] == "Invalid email or password."

    unknown = await client.post(
        "/api/v1/auth/login",
        json={"email": "ghost@testflow.org", "password": "WrongPassword9"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["error"]["message"] == "Invalid email or password."

    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "bob@testflow.org", "password": "StrongPass1"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    old_refresh = login_res.cookies.get("testflow_refresh")
    assert old_refresh

    # Refresh rotates cookie
    refresh_res = await client.post(
        "/api/v1/auth/refresh", cookies={"testflow_refresh": old_refresh}
    )
    assert refresh_res.status_code == 200
    new_refresh = refresh_res.cookies.get("testflow_refresh")
    assert new_refresh and new_refresh != old_refresh

    # Old rotated token must be rejected
    replay = await client.post("/api/v1/auth/refresh", cookies={"testflow_refresh": old_refresh})
    assert replay.status_code == 401

    # Logout revokes active refresh token
    logout_res = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
        cookies={"testflow_refresh": new_refresh},
    )
    assert logout_res.status_code == 200

    post_logout = await client.post(
        "/api/v1/auth/refresh", cookies={"testflow_refresh": new_refresh}
    )
    assert post_logout.status_code == 401


async def test_protected_endpoint_profile_update_and_password_change(client: AsyncClient) -> None:
    unauth = await client.get("/api/v1/auth/me")
    assert unauth.status_code == 401

    await _register(client, email="carol@testflow.org", full_name="Carol Dev", role="developer")
    token = await _login(client, email="carol@testflow.org")
    headers = {"Authorization": f"Bearer {token}"}

    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["role"] == "developer"

    patched = await client.patch(
        "/api/v1/auth/me", headers=headers, json={"full_name": "Carol Lead"}
    )
    assert patched.status_code == 200
    assert patched.json()["full_name"] == "Carol Lead"

    bad_pw = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "WrongPassword1", "new_password": "NewStrongPass2"},
    )
    assert bad_pw.status_code == 400

    ok_pw = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "StrongPass1", "new_password": "NewStrongPass2"},
    )
    assert ok_pw.status_code == 200

    old_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "carol@testflow.org", "password": "StrongPass1"},
    )
    assert old_login.status_code == 401
    new_token = await _login(client, email="carol@testflow.org", password="NewStrongPass2")
    assert new_token


async def test_rbac_admin_endpoint_and_cross_user_project_isolation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _register(client, email="owner@testflow.org", role="tester")
    await _register(client, email="intruder@testflow.org", role="developer")

    admin_user = User(
        email="admin@testflow.org",
        full_name="Site Admin",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN.value,
        is_active=True,
    )
    db_session.add(admin_user)
    await db_session.commit()

    owner_token = await _login(client, email="owner@testflow.org")
    intruder_token = await _login(client, email="intruder@testflow.org")
    admin_token = await _login(client, email="admin@testflow.org", password="AdminPass1")

    # Non-admin denied on /users
    assert (
        await client.get("/api/v1/users", headers={"Authorization": f"Bearer {owner_token}"})
    ).status_code == 403
    users_res = await client.get(
        "/api/v1/users", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert users_res.status_code == 200
    assert users_res.json()["total"] == 3

    # Owner creates project
    create_res = await client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "name": "Private QA App",
            "key": "PRIV",
            "description": "Belongs only to owner.",
            "base_url": "https://private.example.com",
        },
    )
    assert create_res.status_code == 201
    project_id = create_res.json()["id"]

    # Intruder cannot read, update, delete, or list members of owner's project
    intruder_headers = {"Authorization": f"Bearer {intruder_token}"}
    assert (
        await client.get(f"/api/v1/projects/{project_id}", headers=intruder_headers)
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/projects/{project_id}",
            headers=intruder_headers,
            json={"name": "Hacked"},
        )
    ).status_code == 403
    assert (
        await client.delete(f"/api/v1/projects/{project_id}", headers=intruder_headers)
    ).status_code == 403
    assert (
        await client.get(f"/api/v1/projects/{project_id}/members", headers=intruder_headers)
    ).status_code == 403

    # Intruder's project list excludes owner's project
    intruder_list = await client.get("/api/v1/projects", headers=intruder_headers)
    assert intruder_list.status_code == 200
    assert intruder_list.json()["total"] == 0

    # Admin can inspect across projects
    admin_get = await client.get(
        f"/api/v1/projects/{project_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_get.status_code == 200
