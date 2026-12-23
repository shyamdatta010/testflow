"""Project domain service enforcing strict ownership and membership authorization."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import ProjectStatus, UserRole
from app.models.project import Project, ProjectMember
from app.models.user import User
from app.repositories.project_repo import ProjectRepository
from app.repositories.user_repo import ActivityLogRepository, UserRepository
from app.schemas.project import (
    ProjectActivityRead,
    ProjectCreateRequest,
    ProjectMemberCreateRequest,
    ProjectMemberRead,
    ProjectStatsRead,
    ProjectUpdateRequest,
)


class ProjectService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._projects = ProjectRepository(session)
        self._users = UserRepository(session)
        self._logs = ActivityLogRepository(session)

    async def list_projects(
        self,
        *,
        user: User,
        page: int,
        page_size: int,
    ) -> tuple[list[Project], int]:
        offset = (page - 1) * page_size
        return await self._projects.list_accessible(
            user_id=user.id,
            is_admin=user.role == UserRole.ADMIN.value,
            offset=offset,
            limit=page_size,
        )

    async def create_project(self, *, user: User, payload: ProjectCreateRequest) -> Project:
        existing = await self._projects.get_by_key(payload.key)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Project key '{payload.key}' is already in use.",
            )
        project = await self._projects.create(
            name=payload.name,
            key=payload.key,
            description=payload.description,
            base_url=payload.base_url,
            created_by=user.id,
            creator_role=user.role,
        )
        await self._logs.record(
            user_id=user.id,
            action="project.created",
            entity_type="project",
            entity_id=project.id,
            metadata={"key": project.key},
        )
        await self._session.commit()
        await self._session.refresh(project)
        return project

    async def get_project_authorized(self, *, user: User, project_id: uuid.UUID) -> Project:
        project = await self._projects.get_by_id(project_id)
        if project is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
        await self._ensure_read_access(user=user, project=project)
        return project

    async def update_project(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        payload: ProjectUpdateRequest,
    ) -> Project:
        project = await self.get_project_authorized(user=user, project_id=project_id)
        self._ensure_manage_access(user=user, project=project)

        if payload.name is not None:
            project.name = payload.name.strip()
        if payload.description is not None:
            project.description = payload.description.strip()
        if payload.base_url is not None:
            project.base_url = payload.base_url
        if payload.status is not None:
            project.status = payload.status.value

        await self._logs.record(
            user_id=user.id,
            action="project.updated",
            entity_type="project",
            entity_id=project.id,
            metadata={"key": project.key},
        )
        await self._session.commit()
        await self._session.refresh(project)
        return project

    async def delete_project(self, *, user: User, project_id: uuid.UUID) -> None:
        project = await self.get_project_authorized(user=user, project_id=project_id)
        self._ensure_manage_access(user=user, project=project)
        await self._logs.record(
            user_id=user.id,
            action="project.deleted",
            entity_type="project",
            entity_id=project.id,
            metadata={"key": project.key},
        )
        await self._projects.delete(project)
        await self._session.commit()

    async def archive_project(self, *, user: User, project_id: uuid.UUID) -> Project:
        project = await self.get_project_authorized(user=user, project_id=project_id)
        self._ensure_manage_access(user=user, project=project)
        project.status = ProjectStatus.ARCHIVED.value
        await self._logs.record(
            user_id=user.id,
            action="project.archived",
            entity_type="project",
            entity_id=project.id,
            metadata={"key": project.key},
        )
        await self._session.commit()
        await self._session.refresh(project)
        return project

    async def get_stats(self, *, user: User, project_id: uuid.UUID) -> ProjectStatsRead:
        project = await self.get_project_authorized(user=user, project_id=project_id)
        counts = await self._projects.get_stats(project.id)
        from app.services.requirement_service import compute_portfolio_rtm_summary

        rtm = await compute_portfolio_rtm_summary(self._session, [project.id])
        return ProjectStatsRead(
            project_id=project.id,
            total_suites=int(counts["total_suites"]),
            total_cases=int(counts["total_cases"]),
            automated_cases=int(counts["automated_cases"]),
            manual_cases=int(counts["manual_cases"]),
            total_runs=int(counts["total_runs"]),
            pass_rate=float(counts["pass_rate"]),
            open_defects=int(counts["open_defects"]),
            member_count=int(counts["member_count"]),
            total_requirements=rtm.total_requirements,
            verified_requirements=rtm.verified_requirements_count,
            requirement_verification_pct=rtm.verification_coverage_pct,
        )

    async def get_activity(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        limit: int = 20,
    ) -> list[ProjectActivityRead]:
        await self.get_project_authorized(user=user, project_id=project_id)
        rows = await self._projects.list_activity(project_id=project_id, limit=limit)
        return [
            ProjectActivityRead(
                id=log.id,
                user_id=log.user_id,
                actor_name=actor_name,
                action=log.action,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                metadata_json=log.metadata_json,
                created_at=log.created_at,
            )
            for log, actor_name in rows
        ]

    async def list_members(self, *, user: User, project_id: uuid.UUID) -> list[ProjectMemberRead]:
        await self.get_project_authorized(user=user, project_id=project_id)
        pairs = await self._projects.list_members_with_users(project_id)
        return [
            ProjectMemberRead(
                project_id=m.project_id,
                user_id=m.user_id,
                project_role=UserRole(m.project_role),
                joined_at=m.joined_at,
                full_name=u.full_name,
                email=u.email,
            )
            for m, u in pairs
        ]

    async def add_member(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        payload: ProjectMemberCreateRequest,
    ) -> ProjectMember:
        project = await self.get_project_authorized(user=user, project_id=project_id)
        self._ensure_manage_access(user=user, project=project)
        target = await self._users.get_by_id(payload.user_id)
        if target is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        member = await self._projects.upsert_member(
            project_id=project.id,
            user_id=target.id,
            project_role=payload.project_role.value,
        )
        await self._logs.record(
            user_id=user.id,
            action="project.member_added",
            entity_type="project",
            entity_id=project.id,
            metadata={"target_user_id": str(target.id), "role": member.project_role},
        )
        await self._session.commit()
        await self._session.refresh(member)
        return member

    async def remove_member(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        target_user_id: uuid.UUID,
    ) -> None:
        project = await self.get_project_authorized(user=user, project_id=project_id)
        self._ensure_manage_access(user=user, project=project)
        if target_user_id == project.created_by:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove the project owner.",
            )
        member = await self._projects.get_membership(project.id, target_user_id)
        if member is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found.")
        await self._projects.remove_member(member)
        await self._logs.record(
            user_id=user.id,
            action="project.member_removed",
            entity_type="project",
            entity_id=project.id,
            metadata={"target_user_id": str(target_user_id)},
        )
        await self._session.commit()

    async def ensure_project_write_access(self, *, user: User, project_id: uuid.UUID) -> Project:
        """Verify project membership AND block global or project-level read-only viewers."""
        project = await self.get_project_authorized(user=user, project_id=project_id)
        if user.role == UserRole.ADMIN.value:
            return project
        if user.role == UserRole.VIEWER.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Read-only viewer role cannot modify or execute project resources.",
            )
        if project.created_by == user.id:
            return project
        member = await self._projects.get_membership(project.id, user.id)
        if member is not None and member.project_role == UserRole.VIEWER.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Read-only viewer membership cannot modify or execute project resources.",
            )
        return project

    async def _ensure_read_access(self, *, user: User, project: Project) -> None:
        if user.role == UserRole.ADMIN.value or project.created_by == user.id:
            return
        member = await self._projects.get_membership(project.id, user.id)
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this project.",
            )

    def _ensure_manage_access(self, *, user: User, project: Project) -> None:
        if user.role == UserRole.ADMIN.value:
            return
        if user.role != UserRole.VIEWER.value and project.created_by == user.id:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only project owners or administrators can modify this project.",
        )
