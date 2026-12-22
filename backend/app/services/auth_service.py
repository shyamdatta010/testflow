"""Authentication, token rotation, user profile, and RBAC domain service."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.user_repo import (
    ActivityLogRepository,
    RefreshTokenRepository,
    UserRepository,
)
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserRoleUpdateRequest,
)


@dataclass
class IssuedSession:
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    user: User


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._tokens = RefreshTokenRepository(session)
        self._logs = ActivityLogRepository(session)

    async def register(self, payload: RegisterRequest) -> User:
        existing = await self._users.get_by_email(payload.email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        user = await self._users.create(
            email=str(payload.email),
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role=payload.role,
        )
        await self._logs.record(
            user_id=user.id,
            action="auth.register",
            entity_type="auth",
            entity_id=user.id,
            metadata={"role": user.role},
        )
        await self._session.commit()
        await self._session.refresh(user)
        return user

    async def login(self, payload: LoginRequest) -> IssuedSession:
        user = await self._users.get_by_email(payload.email)
        # Generic message prevents email/user enumeration.
        if user is None or not verify_password(payload.password, user.password_hash):
            await self._logs.record(
                user_id=user.id if user else None,
                action="auth.login_failed",
                entity_type="auth",
                entity_id=user.id if user else None,
                metadata={"reason": "invalid_credentials"},
            )
            await self._session.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive.",
            )

        issued = await self._issue_session(user)
        await self._logs.record(
            user_id=user.id,
            action="auth.login",
            entity_type="auth",
            entity_id=user.id,
        )
        await self._session.commit()
        return issued

    async def refresh(self, raw_refresh_token: str | None) -> IssuedSession:
        if not raw_refresh_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token missing.",
            )
        digest = hash_token(raw_refresh_token)
        stored = await self._tokens.get_active_by_hash(digest)
        if stored is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token.",
            )
        user = await self._users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account unavailable.",
            )

        # Rotate refresh token on every exchange to detect replay.
        await self._tokens.revoke(stored)
        issued = await self._issue_session(user)
        await self._session.commit()
        return issued

    async def logout(self, *, user: User | None, raw_refresh_token: str | None) -> None:
        if raw_refresh_token:
            digest = hash_token(raw_refresh_token)
            stored = await self._tokens.get_active_by_hash(digest)
            if stored is not None:
                await self._tokens.revoke(stored)
        if user is not None:
            await self._logs.record(
                user_id=user.id,
                action="auth.logout",
                entity_type="auth",
                entity_id=user.id,
            )
        await self._session.commit()

    async def update_profile(self, *, user: User, payload: ProfileUpdateRequest) -> User:
        user.full_name = payload.full_name
        await self._logs.record(
            user_id=user.id,
            action="user.profile_updated",
            entity_type="auth",
            entity_id=user.id,
        )
        await self._session.commit()
        await self._session.refresh(user)
        return user

    async def change_password(self, *, user: User, payload: ChangePasswordRequest) -> None:
        if not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )
        user.password_hash = hash_password(payload.new_password)
        await self._tokens.revoke_all_for_user(user.id)
        await self._logs.record(
            user_id=user.id,
            action="auth.password_changed",
            entity_type="auth",
            entity_id=user.id,
        )
        await self._session.commit()

    async def list_users(self, *, page: int, page_size: int) -> tuple[list[User], int]:
        offset = (page - 1) * page_size
        return await self._users.list_users(offset=offset, limit=page_size)

    async def admin_update_user(
        self,
        *,
        actor: User,
        target_user_id: uuid.UUID,
        payload: UserRoleUpdateRequest,
    ) -> User:
        target = await self._users.get_by_id(target_user_id)
        if target is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        if target.id == actor.id and payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot deactivate their own account.",
            )
        if payload.role is not None:
            target.role = payload.role.value
        if payload.is_active is not None:
            target.is_active = payload.is_active
            if not payload.is_active:
                await self._tokens.revoke_all_for_user(target.id)
        await self._logs.record(
            user_id=actor.id,
            action="user.admin_updated",
            entity_type="auth",
            entity_id=target.id,
            metadata={"role": target.role, "is_active": target.is_active},
        )
        await self._session.commit()
        await self._session.refresh(target)
        return target

    async def _issue_session(self, user: User) -> IssuedSession:
        access_token, access_expires_at = create_access_token(
            user_id=user.id,
            role=user.role,
            settings=self._settings,
        )
        raw_refresh, refresh_hash, refresh_expires = create_refresh_token(self._settings)
        await self._tokens.create(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=refresh_expires,
        )
        return IssuedSession(
            access_token=access_token,
            access_expires_at=access_expires_at,
            refresh_token=raw_refresh,
            user=user,
        )


def user_is_admin(user: User) -> bool:
    return user.role == UserRole.ADMIN.value
