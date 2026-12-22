"""Async SQLAlchemy repositories for test suites and test cases."""

from __future__ import annotations

import uuid

from sqlalchemy import asc, case, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.execution import TestRun
from app.models.testing import TestCase, TestStep, TestSuite
from app.schemas.testing import TestStepDTO


class TestSuiteRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, suite_id: uuid.UUID) -> TestSuite | None:
        return await self._session.get(TestSuite, suite_id)

    async def get_by_name(self, project_id: uuid.UUID, name: str) -> TestSuite | None:
        stmt = select(TestSuite).where(
            TestSuite.project_id == project_id,
            func.lower(TestSuite.name) == name.strip().lower(),
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_by_project(
        self,
        *,
        project_id: uuid.UUID,
        search: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[tuple[TestSuite, int, str | None]], int]:
        base = select(TestSuite).where(TestSuite.project_id == project_id)
        if search:
            term = f"%{search.strip().lower()}%"
            base = base.where(
                or_(
                    func.lower(TestSuite.name).like(term),
                    func.lower(TestSuite.description).like(term),
                )
            )
        total = int(
            (
                await self._session.execute(select(func.count()).select_from(base.subquery()))
            ).scalar_one()
        )
        rows = list(
            (
                await self._session.execute(
                    base.order_by(TestSuite.updated_at.desc()).offset(offset).limit(limit)
                )
            )
            .scalars()
            .all()
        )
        suite_ids = [s.id for s in rows]
        counts_map: dict[uuid.UUID, int] = {}
        last_status_map: dict[uuid.UUID, str] = {}
        if suite_ids:
            cnt_rows = (
                await self._session.execute(
                    select(TestCase.suite_id, func.count(TestCase.id))
                    .where(TestCase.suite_id.in_(suite_ids))
                    .group_by(TestCase.suite_id)
                )
            ).all()
            for sid, cnt in cnt_rows:
                if sid is not None:
                    counts_map[sid] = int(cnt)
            run_rows = (
                await self._session.execute(
                    select(TestRun.suite_id, TestRun.status)
                    .where(TestRun.suite_id.in_(suite_ids))
                    .order_by(TestRun.created_at.desc())
                )
            ).all()
            for sid, r_status in run_rows:
                if sid is not None and sid not in last_status_map:
                    last_status_map[sid] = r_status

        return [(s, counts_map.get(s.id, 0), last_status_map.get(s.id)) for s in rows], total

    async def create(
        self,
        *,
        project_id: uuid.UUID,
        name: str,
        description: str,
        created_by: uuid.UUID,
    ) -> TestSuite:
        suite = TestSuite(
            project_id=project_id,
            name=name.strip(),
            description=description.strip(),
            created_by=created_by,
        )
        self._session.add(suite)
        await self._session.flush()
        return suite

    async def delete(self, suite: TestSuite) -> None:
        await self._session.delete(suite)
        await self._session.flush()

    async def list_runs(self, *, suite_id: uuid.UUID, limit: int = 20) -> list[TestRun]:
        stmt = (
            select(TestRun)
            .where(TestRun.suite_id == suite_id)
            .order_by(TestRun.created_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())


class TestCaseRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, case_id: uuid.UUID) -> TestCase | None:
        stmt = (
            select(TestCase)
            .where(TestCase.id == case_id)
            .options(selectinload(TestCase.steps))
            .execution_options(populate_existing=True)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def next_code(self, *, project_id: uuid.UUID, project_key: str) -> str:
        """Generate a unique sequential project-scoped code (e.g. SHOP-TC-001)."""
        prefix = f"{project_key.upper()}-TC-"
        stmt = select(TestCase.code).where(TestCase.project_id == project_id)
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
        suite_id: uuid.UUID | None = None,
        case_type: str | None = None,
        category: str | None = None,
        execution_type: str | None = None,
        priority: str | None = None,
        status: str | None = None,
        source: str | None = None,
        search: str | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[tuple[TestCase, str | None]], int]:
        filters = [TestCase.project_id == project_id]
        if suite_id is not None:
            filters.append(TestCase.suite_id == suite_id)
        if case_type:
            filters.append(TestCase.type == case_type)
        if category:
            filters.append(TestCase.category == category)
        if execution_type:
            filters.append(TestCase.execution_type == execution_type)
        if priority:
            filters.append(TestCase.priority == priority)
        if status:
            filters.append(TestCase.status == status)
        if source:
            filters.append(TestCase.source == source)
        if search:
            term = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(TestCase.code).like(term),
                    func.lower(TestCase.title).like(term),
                    func.lower(TestCase.description).like(term),
                )
            )

        total_stmt = select(func.count(TestCase.id)).where(*filters)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        priority_rank = case(
            (TestCase.priority == "critical", 4),
            (TestCase.priority == "high", 3),
            (TestCase.priority == "medium", 2),
            else_=1,
        )
        sort_col = {
            "code": TestCase.code,
            "title": TestCase.title,
            "priority": priority_rank,
            "updated_at": TestCase.updated_at,
            "created_at": TestCase.created_at,
        }.get(sort_by, TestCase.created_at)
        order_expr = asc(sort_col) if sort_dir == "asc" else desc(sort_col)

        stmt = (
            select(TestCase, TestSuite.name)
            .outerjoin(TestSuite, TestCase.suite_id == TestSuite.id)
            .where(*filters)
            .options(selectinload(TestCase.steps))
            .order_by(order_expr)
            .offset(offset)
            .limit(limit)
        )
        rows: list[tuple[TestCase, str | None]] = [
            (row[0], row[1]) for row in (await self._session.execute(stmt)).all()
        ]
        return rows, total

    async def list_all_for_export(
        self, *, project_id: uuid.UUID
    ) -> list[tuple[TestCase, str | None]]:
        stmt = (
            select(TestCase, TestSuite.name)
            .outerjoin(TestSuite, TestCase.suite_id == TestSuite.id)
            .where(TestCase.project_id == project_id)
            .options(selectinload(TestCase.steps))
            .order_by(TestCase.code.asc())
        )
        return [(row[0], row[1]) for row in (await self._session.execute(stmt)).all()]

    async def create(
        self,
        *,
        project_id: uuid.UUID,
        suite_id: uuid.UUID | None,
        code: str,
        title: str,
        description: str,
        case_type: str,
        category: str,
        execution_type: str,
        priority: str,
        status: str,
        tags: list[str],
        source: str,
        preconditions: str,
        expected_result: str,
        request_config: dict[str, object] | None,
        created_by: uuid.UUID,
        steps: list[TestStepDTO],
    ) -> TestCase:
        test_case = TestCase(
            project_id=project_id,
            suite_id=suite_id,
            code=code,
            title=title.strip(),
            description=description.strip(),
            type=case_type,
            category=category,
            execution_type=execution_type,
            priority=priority,
            status=status,
            tags=tags,
            source=source,
            preconditions=preconditions.strip(),
            expected_result=expected_result.strip(),
            request_config=request_config,
            created_by=created_by,
        )
        self._session.add(test_case)
        await self._session.flush()

        for idx, step in enumerate(sorted(steps, key=lambda s: s.step_order), start=1):
            self._session.add(
                TestStep(
                    test_case_id=test_case.id,
                    step_order=idx,
                    action=step.action.strip(),
                    selector=step.selector.strip(),
                    input_value=step.input_value,
                    expected_value=step.expected_value,
                    timeout_ms=step.timeout_ms,
                )
            )
        await self._session.flush()
        return test_case

    async def replace_steps(self, *, test_case: TestCase, steps: list[TestStepDTO]) -> None:
        # Delete & flush first to satisfy UNIQUE(test_case_id, step_order).
        for existing in list(test_case.steps):
            await self._session.delete(existing)
        await self._session.flush()

        for idx, step in enumerate(sorted(steps, key=lambda s: s.step_order), start=1):
            self._session.add(
                TestStep(
                    test_case_id=test_case.id,
                    step_order=idx,
                    action=step.action.strip(),
                    selector=step.selector.strip(),
                    input_value=step.input_value,
                    expected_value=step.expected_value,
                    timeout_ms=step.timeout_ms,
                )
            )
        await self._session.flush()

    async def delete(self, test_case: TestCase) -> None:
        await self._session.delete(test_case)
        await self._session.flush()
