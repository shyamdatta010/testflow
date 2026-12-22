"""Administrator user-management endpoints (/api/v1/users)."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_auth_service, require_roles
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import UserRead, UserRoleUpdateRequest
from app.services.auth_service import AuthService

router = APIRouter(prefix="/users", tags=["Users (Admin)"])


@router.get("", response_model=dict[str, Any])
async def list_users(
    _admin: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    users, total = await auth_service.list_users(page=page, page_size=page_size)
    return {
        "items": [UserRead.model_validate(u).model_dump(mode="json") for u in users],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch("/{user_id}", response_model=UserRead)
async def update_user_role(
    user_id: uuid.UUID,
    payload: UserRoleUpdateRequest,
    admin: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserRead:
    user = await auth_service.admin_update_user(
        actor=admin,
        target_user_id=user_id,
        payload=payload,
    )
    return UserRead.model_validate(user)
