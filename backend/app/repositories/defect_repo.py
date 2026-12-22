"""Async SQLAlchemy repository for defects, comments, attachments & activity history."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.defect import Defect, DefectAttachment, DefectComment
from app.models.report import ActivityLog
from app.models.user import User


class DefectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, defect_id: uuid.UUID) -> Defect | None:
        stmt = (
            select(Defect)
            .where(Defect.id == defect_id)
            .options(
                selectinload(Defect.comments),
                selectinload(Defect.attachments),
            )
            .execution_options(populate_existing=True)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def next_code(self, *, project_id: uuid.UUID, project_key: str) -> str:
        prefix = f"{project_key.upper()}-BUG-"
        stmt = select(Defect.code).where(Defect.project_id == project_id)
        existing_codes = list((await self._session.execute(stmt)).scalars().all())
        max_num = 0
        for code in existing_codes:
            if code.startswith(prefix):
                suffix = code[len(prefix) :]
                if suffix.isdigit():
                    max_num = max(max_num, int(suffix))
        return f"{prefix}{max_num + 1:03d}"

    async def list_by_project(
        self,
        *,
        project_id: uuid.UUID,
        status: str | None = None,
        severity: str | None = None,
        priority: str | None = None,
        assigned_to: uuid.UUID | None = None,
        unassigned_only: bool = False,
        search: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Defect], int]:
        filters = [Defect.project_id == project_id]
        if status:
            filters.append(Defect.status == status)
        if severity:
            filters.append(Defect.severity == severity)
        if priority:
            filters.append(Defect.priority == priority)
        if unassigned_only:
            filters.append(Defect.assigned_to.is_(None))
        elif assigned_to is not None:
            filters.append(Defect.assigned_to == assigned_to)
        if search:
            term = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(Defect.code).like(term),
                    func.lower(Defect.title).like(term),
                    func.lower(Defect.description).like(term),
                )
            )

        total = int(
            (
                await self._session.execute(select(func.count(Defect.id)).where(*filters))
            ).scalar_one()
        )
        stmt = (
            select(Defect)
            .where(*filters)
            .options(
                selectinload(Defect.comments),
                selectinload(Defect.attachments),
            )
            .order_by(Defect.updated_at.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return rows, total

    async def create(self, defect: Defect) -> Defect:
        self._session.add(defect)
        await self._session.flush()
        return defect

    async def delete(self, defect: Defect) -> None:
        await self._session.delete(defect)
        await self._session.flush()

    async def add_comment(
        self,
        *,
        defect_id: uuid.UUID,
        author_id: uuid.UUID,
        body: str,
    ) -> DefectComment:
        comment = DefectComment(
            defect_id=defect_id,
            author_id=author_id,
            body=body.strip(),
        )
        self._session.add(comment)
        await self._session.flush()
        return comment

    async def add_attachment(
        self,
        *,
        defect_id: uuid.UUID,
        uploaded_by: uuid.UUID,
        original_filename: str,
        storage_path: str,
        mime_type: str,
        size_bytes: int,
    ) -> DefectAttachment:
        att = DefectAttachment(
            defect_id=defect_id,
            uploaded_by=uploaded_by,
            original_filename=original_filename[:200],
            storage_path=storage_path,
            mime_type=mime_type,
            size_bytes=size_bytes,
        )
        self._session.add(att)
        await self._session.flush()
        return att

    async def get_attachment(self, attachment_id: uuid.UUID) -> DefectAttachment | None:
        return await self._session.get(DefectAttachment, attachment_id)

    async def delete_attachment(self, attachment: DefectAttachment) -> None:
        await self._session.delete(attachment)
        await self._session.flush()

    async def list_activity(
        self,
        *,
        defect_id: uuid.UUID,
        limit: int = 50,
    ) -> list[tuple[ActivityLog, str | None]]:
        stmt = (
            select(ActivityLog, User.full_name)
            .outerjoin(User, ActivityLog.user_id == User.id)
            .where(ActivityLog.entity_type == "defect", ActivityLog.entity_id == defect_id)
            .order_by(ActivityLog.created_at.desc())
            .limit(limit)
        )
        return [(row[0], row[1]) for row in (await self._session.execute(stmt)).all()]

