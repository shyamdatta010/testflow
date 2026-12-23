"""Async SQLAlchemy repository for Requirements and RTM join links."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import CursorResult, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.requirement import Requirement, RequirementTestCaseLink
from app.models.testing import TestCase
from app.models.user import User


class RequirementRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, requirement_id: uuid.UUID) -> Requirement | None:
        return await self._session.get(Requirement, requirement_id)

    async def get_by_code(self, project_id: uuid.UUID, code: str) -> Requirement | None:
        stmt = select(Requirement).where(
            Requirement.project_id == project_id,
            func.upper(Requirement.code) == code.strip().upper(),
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def next_code(self, project_id: uuid.UUID, project_key: str, category: str) -> str:
        short = "NFR" if category == "non_functional" else "FR"
        prefix = f"{project_key.upper()}-{short}-"
        stmt = select(Requirement.code).where(
            Requirement.project_id == project_id,
            Requirement.code.like(f"{prefix}%"),
        )
        codes = list((await self._session.execute(stmt)).scalars().all())
        max_num = 0
        for code in codes:
            suffix = code[len(prefix) :]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
        return f"{prefix}{max_num + 1:03d}"

    async def list_by_project(
        self,
        *,
        project_id: uuid.UUID,
        category: str | None = None,
        moscow: str | None = None,
        status_filter: str | None = None,
        priority: str | None = None,
        owner_id: uuid.UUID | None = None,
        search: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[tuple[Requirement, str | None]], int]:
        filters: list[Any] = [Requirement.project_id == project_id]
        if category and category != "all":
            filters.append(Requirement.category == category)
        if moscow and moscow != "all":
            filters.append(Requirement.moscow == moscow)
        if status_filter and status_filter != "all":
            filters.append(Requirement.status == status_filter)
        if priority and priority != "all":
            filters.append(Requirement.priority == priority)
        if owner_id is not None:
            filters.append(Requirement.owner_id == owner_id)
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(Requirement.code).like(term),
                    func.lower(Requirement.title).like(term),
                    func.lower(Requirement.description).like(term),
                    func.lower(Requirement.acceptance_criteria).like(term),
                )
            )

        total = int(
            (
                await self._session.execute(select(func.count(Requirement.id)).where(*filters))
            ).scalar_one()
        )
        stmt = (
            select(Requirement, User.full_name)
            .outerjoin(User, Requirement.owner_id == User.id)
            .where(*filters)
            .order_by(Requirement.code.asc())
            .offset(offset)
            .limit(limit)
        )
        rows: list[tuple[Requirement, str | None]] = [
            (r[0], r[1]) for r in (await self._session.execute(stmt)).all()
        ]
        return rows, total

    async def list_linked_cases_map(
        self, requirement_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[TestCase]]:
        if not requirement_ids:
            return {}
        stmt = (
            select(RequirementTestCaseLink.requirement_id, TestCase)
            .join(TestCase, RequirementTestCaseLink.test_case_id == TestCase.id)
            .where(RequirementTestCaseLink.requirement_id.in_(requirement_ids))
            .order_by(TestCase.code.asc())
        )
        result: dict[uuid.UUID, list[TestCase]] = {rid: [] for rid in requirement_ids}
        for rid, case in (await self._session.execute(stmt)).all():
            result.setdefault(rid, []).append(case)
        return result

    async def list_requirements_for_case(
        self, case_id: uuid.UUID
    ) -> list[tuple[Requirement, str | None]]:
        stmt = (
            select(Requirement, User.full_name)
            .join(
                RequirementTestCaseLink,
                RequirementTestCaseLink.requirement_id == Requirement.id,
            )
            .outerjoin(User, Requirement.owner_id == User.id)
            .where(RequirementTestCaseLink.test_case_id == case_id)
            .order_by(Requirement.code.asc())
        )
        return [(r[0], r[1]) for r in (await self._session.execute(stmt)).all()]

    async def list_requirement_codes_for_cases(
        self, case_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[dict[str, str]]]:
        if not case_ids:
            return {}
        stmt = (
            select(
                RequirementTestCaseLink.test_case_id,
                Requirement.id,
                Requirement.code,
                Requirement.title,
            )
            .join(Requirement, RequirementTestCaseLink.requirement_id == Requirement.id)
            .where(RequirementTestCaseLink.test_case_id.in_(case_ids))
            .order_by(Requirement.code.asc())
        )
        mapping: dict[uuid.UUID, list[dict[str, str]]] = {cid: [] for cid in case_ids}
        for cid, rid, code, title in (await self._session.execute(stmt)).all():
            mapping.setdefault(cid, []).append({"id": str(rid), "code": code, "title": title})
        return mapping

    async def add_links(
        self,
        *,
        requirement_id: uuid.UUID,
        test_case_ids: list[uuid.UUID],
        linked_by: uuid.UUID,
    ) -> int:
        existing = set(
            (
                await self._session.execute(
                    select(RequirementTestCaseLink.test_case_id).where(
                        RequirementTestCaseLink.requirement_id == requirement_id
                    )
                )
            )
            .scalars()
            .all()
        )
        added = 0
        for cid in dict.fromkeys(test_case_ids):
            if cid in existing:
                continue
            self._session.add(
                RequirementTestCaseLink(
                    requirement_id=requirement_id,
                    test_case_id=cid,
                    linked_by=linked_by,
                )
            )
            added += 1
        await self._session.flush()
        return added

    async def remove_link(self, requirement_id: uuid.UUID, test_case_id: uuid.UUID) -> bool:
        result: CursorResult[Any] = await self._session.execute(  # type: ignore[assignment]
            delete(RequirementTestCaseLink).where(
                RequirementTestCaseLink.requirement_id == requirement_id,
                RequirementTestCaseLink.test_case_id == test_case_id,
            )
        )
        await self._session.flush()
        return (result.rowcount or 0) > 0

    async def sync_requirements_for_case(
        self,
        *,
        test_case_id: uuid.UUID,
        requirement_ids: list[uuid.UUID],
        linked_by: uuid.UUID,
    ) -> None:
        target = set(requirement_ids)
        existing = set(
            (
                await self._session.execute(
                    select(RequirementTestCaseLink.requirement_id).where(
                        RequirementTestCaseLink.test_case_id == test_case_id
                    )
                )
            )
            .scalars()
            .all()
        )
        to_remove = existing - target
        if to_remove:
            await self._session.execute(
                delete(RequirementTestCaseLink).where(
                    RequirementTestCaseLink.test_case_id == test_case_id,
                    RequirementTestCaseLink.requirement_id.in_(list(to_remove)),
                )
            )
        for rid in target - existing:
            self._session.add(
                RequirementTestCaseLink(
                    requirement_id=rid,
                    test_case_id=test_case_id,
                    linked_by=linked_by,
                )
            )
        await self._session.flush()

    async def delete(self, requirement: Requirement) -> None:
        await self._session.delete(requirement)
        await self._session.flush()
