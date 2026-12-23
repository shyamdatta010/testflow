"""Async SQLAlchemy repository for projects and project membership."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.defect import Defect
from app.models.execution import TestRun
from app.models.project import Project, ProjectMember
from app.models.report import ActivityLog
from app.models.testing import TestCase, TestSuite
from app.models.user import User


class ProjectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, project_id: uuid.UUID) -> Project | None:
        return await self._session.get(Project, project_id)

    async def get_by_key(self, key: str) -> Project | None:
        stmt = select(Project).where(func.upper(Project.key) == key.strip().upper())
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_membership(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ProjectMember | None:
        stmt = select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_accessible(
        self,
        *,
        user_id: uuid.UUID,
        is_admin: bool,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Project], int]:
        if is_admin:
            total = int((await self._session.execute(select(func.count(Project.id)))).scalar_one())
            stmt = select(Project).order_by(Project.created_at.desc()).offset(offset).limit(limit)
            return list((await self._session.execute(stmt)).scalars().all()), total

        member_subq = select(ProjectMember.project_id).where(ProjectMember.user_id == user_id)
        access_filter = or_(Project.created_by == user_id, Project.id.in_(member_subq))

        total = int(
            (
                await self._session.execute(select(func.count(Project.id)).where(access_filter))
            ).scalar_one()
        )
        stmt = (
            select(Project)
            .where(access_filter)
            .order_by(Project.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all()), total

    async def create(
        self,
        *,
        name: str,
        key: str,
        description: str,
        base_url: str,
        created_by: uuid.UUID,
        creator_role: str,
    ) -> Project:
        project = Project(
            name=name.strip(),
            key=key.strip().upper(),
            description=description.strip(),
            base_url=base_url.strip(),
            created_by=created_by,
        )
        self._session.add(project)
        await self._session.flush()

        self._session.add(
            ProjectMember(
                project_id=project.id,
                user_id=created_by,
                project_role=creator_role,
            )
        )
        await self._session.flush()
        return project

    async def list_members_with_users(
        self,
        project_id: uuid.UUID,
    ) -> list[tuple[ProjectMember, User]]:
        stmt = (
            select(ProjectMember, User)
            .join(User, ProjectMember.user_id == User.id)
            .where(ProjectMember.project_id == project_id)
            .order_by(ProjectMember.joined_at.asc())
        )
        return [(row[0], row[1]) for row in (await self._session.execute(stmt)).all()]

    async def get_stats(self, project_id: uuid.UUID) -> dict[str, int | float]:
        total_suites = int(
            (
                await self._session.execute(
                    select(func.count(TestSuite.id)).where(TestSuite.project_id == project_id)
                )
            ).scalar_one()
        )
        total_cases = int(
            (
                await self._session.execute(
                    select(func.count(TestCase.id)).where(TestCase.project_id == project_id)
                )
            ).scalar_one()
        )
        automated_cases = int(
            (
                await self._session.execute(
                    select(func.count(TestCase.id)).where(
                        TestCase.project_id == project_id,
                        TestCase.execution_type == "automated",
                    )
                )
            ).scalar_one()
        )
        manual_cases = max(0, total_cases - automated_cases)
        total_runs = int(
            (
                await self._session.execute(
                    select(func.count(TestRun.id)).where(TestRun.project_id == project_id)
                )
            ).scalar_one()
        )
        passed_runs = int(
            (
                await self._session.execute(
                    select(func.count(TestRun.id)).where(
                        TestRun.project_id == project_id,
                        TestRun.status == "completed",
                    )
                )
            ).scalar_one()
        )
        open_defects = int(
            (
                await self._session.execute(
                    select(func.count(Defect.id)).where(
                        Defect.project_id == project_id,
                        Defect.status.in_(["new", "open", "in_progress", "retest", "reopened"]),
                    )
                )
            ).scalar_one()
        )
        member_count = int(
            (
                await self._session.execute(
                    select(func.count(ProjectMember.user_id)).where(
                        ProjectMember.project_id == project_id
                    )
                )
            ).scalar_one()
        )
        pass_rate = round((passed_runs / total_runs) * 100.0, 1) if total_runs > 0 else 0.0
        return {
            "total_suites": total_suites,
            "total_cases": total_cases,
            "automated_cases": automated_cases,
            "manual_cases": manual_cases,
            "total_runs": total_runs,
            "pass_rate": pass_rate,
            "open_defects": open_defects,
            "member_count": member_count,
        }

    async def list_activity(
        self,
        *,
        project_id: uuid.UUID,
        limit: int = 20,
    ) -> list[tuple[ActivityLog, str | None]]:
        from app.models.requirement import Requirement

        suite_ids = select(TestSuite.id).where(TestSuite.project_id == project_id)
        case_ids = select(TestCase.id).where(TestCase.project_id == project_id)
        req_ids = select(Requirement.id).where(Requirement.project_id == project_id)
        stmt = (
            select(ActivityLog, User.full_name)
            .outerjoin(User, ActivityLog.user_id == User.id)
            .where(
                or_(
                    ActivityLog.entity_id == project_id,
                    ActivityLog.entity_id.in_(suite_ids),
                    ActivityLog.entity_id.in_(case_ids),
                    ActivityLog.entity_id.in_(req_ids),
                )
            )
            .order_by(ActivityLog.created_at.desc())
            .limit(limit)
        )
        return [(row[0], row[1]) for row in (await self._session.execute(stmt)).all()]

    async def list_members(self, project_id: uuid.UUID) -> list[ProjectMember]:
        stmt = select(ProjectMember).where(ProjectMember.project_id == project_id)
        return list((await self._session.execute(stmt)).scalars().all())

    async def upsert_member(
        self,
        *,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        project_role: str,
    ) -> ProjectMember:
        existing = await self.get_membership(project_id, user_id)
        if existing is not None:
            existing.project_role = project_role
            await self._session.flush()
            return existing
        member = ProjectMember(
            project_id=project_id,
            user_id=user_id,
            project_role=project_role,
        )
        self._session.add(member)
        await self._session.flush()
        return member

    async def remove_member(self, member: ProjectMember) -> None:
        await self._session.delete(member)
        await self._session.flush()

    async def delete(self, project: Project) -> None:
        await self._session.delete(project)
        await self._session.flush()
