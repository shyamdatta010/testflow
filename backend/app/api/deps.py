"""Shared FastAPI dependencies for DB sessions, auth, RBAC, and services."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Coroutine
from functools import lru_cache
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db_session
from app.core.security import decode_access_token
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.services.ai_adapter import AITestGenerator, GeminiTestGenerator
from app.services.ai_rate_limiter import SlidingWindowRateLimiter
from app.services.ai_service import AIGenerationService
from app.services.auth_service import AuthService
from app.services.defect_service import DefectService
from app.services.manual_execution_service import ManualExecutionService
from app.services.project_service import ProjectService
from app.services.requirement_service import RequirementService
from app.services.testing_service import TestCaseService, TestSuiteService

_bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def get_ai_rate_limiter() -> SlidingWindowRateLimiter:
    settings = get_settings()
    return SlidingWindowRateLimiter(
        max_requests=settings.ai_rate_limit_requests,
        window_seconds=settings.ai_rate_limit_window_seconds,
    )


@lru_cache(maxsize=1)
def get_auth_rate_limiter() -> SlidingWindowRateLimiter:
    settings = get_settings()
    return SlidingWindowRateLimiter(
        max_requests=settings.auth_rate_limit_requests,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )


@lru_cache(maxsize=1)
def get_api_exec_rate_limiter() -> SlidingWindowRateLimiter:
    settings = get_settings()
    return SlidingWindowRateLimiter(
        max_requests=settings.api_exec_rate_limit_requests,
        window_seconds=settings.api_exec_rate_limit_window_seconds,
    )


def get_ai_generator(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AITestGenerator:
    return GeminiTestGenerator(settings=settings)


def get_ai_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    generator: Annotated[AITestGenerator, Depends(get_ai_generator)],
    rate_limiter: Annotated[SlidingWindowRateLimiter, Depends(get_ai_rate_limiter)],
) -> AIGenerationService:
    return AIGenerationService(
        session=session,
        settings=settings,
        generator=generator,
        rate_limiter=rate_limiter,
    )


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthService:
    return AuthService(session=session, settings=settings)


def get_project_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ProjectService:
    return ProjectService(session=session)


def get_suite_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TestSuiteService:
    return TestSuiteService(session=session)


def get_test_case_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TestCaseService:
    return TestCaseService(session=session)


def get_requirement_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RequirementService:
    return RequirementService(session=session)


def get_manual_execution_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ManualExecutionService:
    return ManualExecutionService(session=session, settings=settings)


def get_defect_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DefectService:
    return DefectService(session=session, settings=settings)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials missing.",
        )
    try:
        payload = decode_access_token(credentials.credentials, settings)
        user_id = uuid.UUID(str(payload.get("sub")))
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        ) from exc

    user = await UserRepository(session).get_by_id(user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return user


def require_roles(
    *allowed_roles: UserRole,
) -> Callable[..., Coroutine[Any, Any, User]]:
    """Build a FastAPI dependency requiring one of the specified global roles."""
    allowed_values = {role.value for role in allowed_roles}

    async def checker(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if current_user.role not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role permissions for this operation.",
            )
        return current_user

    return checker


__all__ = [
    "Settings",
    "get_ai_generator",
    "get_ai_rate_limiter",
    "get_api_exec_rate_limiter",
    "get_auth_rate_limiter",
    "get_ai_service",
    "get_auth_service",
    "get_current_user",
    "get_db_session",
    "get_defect_service",
    "get_manual_execution_service",
    "get_project_service",
    "get_requirement_service",
    "get_settings",
    "get_suite_service",
    "get_test_case_service",
    "require_roles",
]
