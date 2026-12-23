"""Domain services for Test Suites, Test Cases, duplication, and CSV import/export."""

from __future__ import annotations

import csv
import io
import uuid
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import (
    ExecutionType,
    TestCaseType,
    TestCategory,
    TestPriority,
    TestSource,
    TestStatus,
)
from app.models.execution import TestRun
from app.models.testing import TestCase, TestSuite
from app.models.user import User
from app.repositories.testing_repo import TestCaseRepository, TestSuiteRepository
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.testing import (
    CsvImportError,
    CsvImportResult,
    TestCaseCreateRequest,
    TestCaseRead,
    TestCaseUpdateRequest,
    TestStepDTO,
    TestStepRead,
    TestSuiteCreateRequest,
    TestSuiteRead,
    TestSuiteUpdateRequest,
)
from app.services.project_service import ProjectService
from app.services.test_case_exchange import (
    MAX_IMPORT_BYTES,
    JsonExportBundle,
    JsonImportPreviewResult,
    JsonImportResult,
    build_json_export_bundle,
    scrub_secrets,
    validate_import_payload,
)

_CSV_COLUMNS = [
    "code",
    "title",
    "suite",
    "type",
    "category",
    "execution_type",
    "priority",
    "status",
    "tags",
    "preconditions",
    "expected_result",
    "steps",
]


def _csv_safe(value: str) -> str:
    """Neutralize spreadsheet formula injection when exporting user-supplied text."""
    if value and value[0] in {"=", "+", "-", "@", "\t", "\r"}:
        return f"'{value}"
    return value


def _to_case_read(
    case: TestCase,
    suite_name: str | None,
    linked_requirements: list[dict[str, str]] | None = None,
) -> TestCaseRead:
    return TestCaseRead(
        id=case.id,
        project_id=case.project_id,
        suite_id=case.suite_id,
        suite_name=suite_name,
        code=case.code,
        title=case.title,
        description=case.description,
        type=TestCaseType(case.type),
        category=TestCategory(case.category),
        execution_type=ExecutionType(case.execution_type),
        priority=TestPriority(case.priority),
        status=TestStatus(case.status),
        tags=list(case.tags or []),
        source=TestSource(case.source),
        preconditions=case.preconditions,
        expected_result=case.expected_result,
        request_config=case.request_config,
        created_by=case.created_by,
        created_at=case.created_at,
        updated_at=case.updated_at,
        steps=[TestStepRead.model_validate(s) for s in case.steps],
        linked_requirements=linked_requirements or [],
    )


class TestSuiteService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._projects = ProjectService(session)
        self._suites = TestSuiteRepository(session)
        self._logs = ActivityLogRepository(session)

    async def list_suites(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[TestSuiteRead], int]:
        await self._projects.get_project_authorized(user=user, project_id=project_id)
        offset = (page - 1) * page_size
        rows, total = await self._suites.list_by_project(
            project_id=project_id,
            search=search,
            offset=offset,
            limit=page_size,
        )
        items = [
            TestSuiteRead(
                id=suite.id,
                project_id=suite.project_id,
                name=suite.name,
                description=suite.description,
                created_by=suite.created_by,
                created_at=suite.created_at,
                updated_at=suite.updated_at,
                case_count=case_count,
                last_run_status=last_status,
            )
            for suite, case_count, last_status in rows
        ]
        return items, total

    async def create_suite(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        payload: TestSuiteCreateRequest,
    ) -> TestSuiteRead:
        await self._projects.ensure_project_write_access(user=user, project_id=project_id)
        existing = await self._suites.get_by_name(project_id, payload.name)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A test suite named '{payload.name}' already exists in this project.",
            )
        suite = await self._suites.create(
            project_id=project_id,
            name=payload.name,
            description=payload.description,
            created_by=user.id,
        )
        await self._logs.record(
            user_id=user.id,
            action="suite.created",
            entity_type="suite",
            entity_id=suite.id,
            metadata={"name": suite.name, "project_id": str(project_id)},
        )
        await self._session.commit()
        await self._session.refresh(suite)
        return TestSuiteRead(
            id=suite.id,
            project_id=suite.project_id,
            name=suite.name,
            description=suite.description,
            created_by=suite.created_by,
            created_at=suite.created_at,
            updated_at=suite.updated_at,
            case_count=0,
            last_run_status=None,
        )

    async def get_suite_authorized(self, *, user: User, suite_id: uuid.UUID) -> TestSuite:
        suite = await self._suites.get_by_id(suite_id)
        if suite is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Suite not found.")
        await self._projects.get_project_authorized(user=user, project_id=suite.project_id)
        return suite

    async def update_suite(
        self,
        *,
        user: User,
        suite_id: uuid.UUID,
        payload: TestSuiteUpdateRequest,
    ) -> TestSuiteRead:
        suite = await self.get_suite_authorized(user=user, suite_id=suite_id)
        await self._projects.ensure_project_write_access(user=user, project_id=suite.project_id)
        if payload.name is not None and payload.name.strip().lower() != suite.name.lower():
            clash = await self._suites.get_by_name(suite.project_id, payload.name)
            if clash is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Suite '{payload.name}' already exists in this project.",
                )
            suite.name = payload.name.strip()
        if payload.description is not None:
            suite.description = payload.description.strip()
        await self._logs.record(
            user_id=user.id,
            action="suite.updated",
            entity_type="suite",
            entity_id=suite.id,
            metadata={"name": suite.name},
        )
        await self._session.commit()
        await self._session.refresh(suite)
        return TestSuiteRead(
            id=suite.id,
            project_id=suite.project_id,
            name=suite.name,
            description=suite.description,
            created_by=suite.created_by,
            created_at=suite.created_at,
            updated_at=suite.updated_at,
        )

    async def delete_suite(self, *, user: User, suite_id: uuid.UUID) -> None:
        suite = await self.get_suite_authorized(user=user, suite_id=suite_id)
        await self._projects.ensure_project_write_access(user=user, project_id=suite.project_id)
        await self._logs.record(
            user_id=user.id,
            action="suite.deleted",
            entity_type="suite",
            entity_id=suite.id,
            metadata={"name": suite.name},
        )
        await self._suites.delete(suite)
        await self._session.commit()

    async def list_suite_runs(
        self,
        *,
        user: User,
        suite_id: uuid.UUID,
        limit: int = 20,
    ) -> list[TestRun]:
        suite = await self.get_suite_authorized(user=user, suite_id=suite_id)
        return await self._suites.list_runs(suite_id=suite.id, limit=limit)


class TestCaseService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._projects = ProjectService(session)
        self._suites = TestSuiteRepository(session)
        self._cases = TestCaseRepository(session)
        self._logs = ActivityLogRepository(session)

    async def list_cases(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        suite_id: uuid.UUID | None,
        case_type: str | None,
        category: str | None,
        execution_type: str | None,
        priority: str | None,
        status_filter: str | None,
        source: str | None,
        search: str | None,
        sort_by: str,
        sort_dir: str,
        page: int,
        page_size: int,
    ) -> tuple[list[TestCaseRead], int]:
        await self._projects.get_project_authorized(user=user, project_id=project_id)
        offset = (page - 1) * page_size
        rows, total = await self._cases.list_by_project(
            project_id=project_id,
            suite_id=suite_id,
            case_type=case_type,
            category=category,
            execution_type=execution_type,
            priority=priority,
            status=status_filter,
            source=source,
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
            offset=offset,
            limit=page_size,
        )
        from app.repositories.requirement_repo import RequirementRepository

        req_map = await RequirementRepository(self._session).list_requirement_codes_for_cases(
            [case.id for case, _ in rows]
        )
        return [_to_case_read(case, sname, req_map.get(case.id, [])) for case, sname in rows], total

    async def create_case(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        payload: TestCaseCreateRequest,
    ) -> TestCaseRead:
        project = await self._projects.ensure_project_write_access(user=user, project_id=project_id)
        suite_name = await self._validate_suite(project.id, payload.suite_id)
        code = await self._cases.next_code(project_id=project.id, project_key=project.key)
        created = await self._cases.create(
            project_id=project.id,
            suite_id=payload.suite_id,
            code=code,
            title=payload.title,
            description=payload.description,
            case_type=payload.type.value,
            category=payload.category.value,
            execution_type=payload.execution_type.value,
            priority=payload.priority.value,
            status=payload.status.value,
            tags=payload.tags,
            source=TestSource.MANUAL.value,
            preconditions=payload.preconditions,
            expected_result=payload.expected_result,
            request_config=payload.request_config,
            created_by=user.id,
            steps=payload.steps,
        )
        await self._logs.record(
            user_id=user.id,
            action="test_case.created",
            entity_type="test_case",
            entity_id=created.id,
            metadata={"code": code, "project_id": str(project.id)},
        )
        await self._session.commit()
        refreshed = await self._cases.get_by_id(created.id)
        assert refreshed is not None
        return _to_case_read(refreshed, suite_name)

    async def get_case_authorized(self, *, user: User, case_id: uuid.UUID) -> TestCaseRead:
        case = await self._cases.get_by_id(case_id)
        if case is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Test case not found.",
            )
        await self._projects.get_project_authorized(user=user, project_id=case.project_id)
        suite_name = None
        if case.suite_id is not None:
            suite = await self._suites.get_by_id(case.suite_id)
            suite_name = suite.name if suite else None
        return _to_case_read(case, suite_name)

    async def update_case(
        self,
        *,
        user: User,
        case_id: uuid.UUID,
        payload: TestCaseUpdateRequest,
    ) -> TestCaseRead:
        case = await self._cases.get_by_id(case_id)
        if case is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Test case not found.",
            )
        await self._projects.ensure_project_write_access(user=user, project_id=case.project_id)

        fields_set = payload.model_fields_set
        if "suite_id" in fields_set:
            await self._validate_suite(case.project_id, payload.suite_id)
            case.suite_id = payload.suite_id
        if payload.title is not None:
            case.title = payload.title.strip()
        if payload.description is not None:
            case.description = payload.description.strip()
        if payload.type is not None:
            case.type = payload.type.value
        if payload.category is not None:
            case.category = payload.category.value
        if payload.execution_type is not None:
            case.execution_type = payload.execution_type.value
        if payload.priority is not None:
            case.priority = payload.priority.value
        if payload.status is not None:
            case.status = payload.status.value
        if payload.tags is not None:
            case.tags = payload.tags
        if payload.preconditions is not None:
            case.preconditions = payload.preconditions.strip()
        if payload.expected_result is not None:
            case.expected_result = payload.expected_result.strip()
        if "request_config" in fields_set:
            case.request_config = payload.request_config
        if payload.steps is not None:
            await self._cases.replace_steps(test_case=case, steps=payload.steps)

        await self._logs.record(
            user_id=user.id,
            action="test_case.updated",
            entity_type="test_case",
            entity_id=case.id,
            metadata={"code": case.code},
        )
        await self._session.commit()
        refreshed = await self._cases.get_by_id(case.id)
        assert refreshed is not None
        suite_name = None
        if refreshed.suite_id is not None:
            suite = await self._suites.get_by_id(refreshed.suite_id)
            suite_name = suite.name if suite else None
        return _to_case_read(refreshed, suite_name)

    async def duplicate_case(self, *, user: User, case_id: uuid.UUID) -> TestCaseRead:
        original = await self._cases.get_by_id(case_id)
        if original is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Test case not found.",
            )
        project = await self._projects.ensure_project_write_access(
            user=user,
            project_id=original.project_id,
        )
        new_code = await self._cases.next_code(project_id=project.id, project_key=project.key)
        copied_steps = [
            TestStepDTO(
                step_order=s.step_order,
                action=s.action,
                selector=s.selector,
                input_value=s.input_value,
                expected_value=s.expected_value,
                timeout_ms=s.timeout_ms,
            )
            for s in original.steps
        ]
        dup = await self._cases.create(
            project_id=project.id,
            suite_id=original.suite_id,
            code=new_code,
            title=f"{original.title} (Copy)",
            description=original.description,
            case_type=original.type,
            category=original.category,
            execution_type=original.execution_type,
            priority=original.priority,
            status=TestStatus.DRAFT.value,
            tags=list(original.tags or []),
            source=original.source,
            preconditions=original.preconditions,
            expected_result=original.expected_result,
            request_config=original.request_config,
            created_by=user.id,
            steps=copied_steps,
        )
        await self._logs.record(
            user_id=user.id,
            action="test_case.duplicated",
            entity_type="test_case",
            entity_id=dup.id,
            metadata={"source_code": original.code, "new_code": new_code},
        )
        await self._session.commit()
        refreshed = await self._cases.get_by_id(dup.id)
        assert refreshed is not None
        suite_name = None
        if refreshed.suite_id is not None:
            suite = await self._suites.get_by_id(refreshed.suite_id)
            suite_name = suite.name if suite else None
        return _to_case_read(refreshed, suite_name)

    async def delete_case(self, *, user: User, case_id: uuid.UUID) -> None:
        case = await self._cases.get_by_id(case_id)
        if case is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Test case not found.",
            )
        await self._projects.ensure_project_write_access(user=user, project_id=case.project_id)
        await self._logs.record(
            user_id=user.id,
            action="test_case.deleted",
            entity_type="test_case",
            entity_id=case.id,
            metadata={"code": case.code},
        )
        await self._cases.delete(case)
        await self._session.commit()

    async def export_csv(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        suite_id: uuid.UUID | None = None,
        case_ids: list[uuid.UUID] | None = None,
    ) -> str:
        await self._projects.get_project_authorized(user=user, project_id=project_id)
        rows = await self._cases.list_all_for_export(project_id=project_id)
        if suite_id is not None:
            rows = [(c, sn) for c, sn in rows if c.suite_id == suite_id]
        if case_ids is not None:
            allowed = set(case_ids)
            rows = [(c, sn) for c, sn in rows if c.id in allowed]
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=_CSV_COLUMNS)
        writer.writeheader()
        for case, suite_name in rows:
            serialized_steps = " | ".join(
                f"{s.action}:{s.selector}:{s.input_value}:{s.expected_value}" for s in case.steps
            )
            writer.writerow(
                {
                    "code": _csv_safe(case.code),
                    "title": _csv_safe(case.title),
                    "suite": _csv_safe(suite_name or ""),
                    "type": case.type,
                    "category": case.category,
                    "execution_type": case.execution_type,
                    "priority": case.priority,
                    "status": case.status,
                    "tags": ",".join(case.tags or []),
                    "preconditions": _csv_safe(case.preconditions),
                    "expected_result": _csv_safe(case.expected_result),
                    "steps": _csv_safe(serialized_steps),
                }
            )
        return buf.getvalue()

    async def _load_existing_dup_index(
        self, project_id: uuid.UUID
    ) -> tuple[set[tuple[str, str]], set[str]]:
        rows = await self._cases.list_all_for_export(project_id=project_id)
        keys = {((sn or "").strip().lower(), c.title.strip().lower()) for c, sn in rows}
        codes = {c.code.strip().upper() for c, _ in rows if c.code}
        return keys, codes

    async def export_json_project(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        suite_id: uuid.UUID | None = None,
        case_ids: list[uuid.UUID] | None = None,
    ) -> JsonExportBundle:
        project = await self._projects.get_project_authorized(user=user, project_id=project_id)
        rows = await self._cases.list_all_for_export(project_id=project_id)
        suite_name: str | None = None
        scope: Literal["project", "suite", "single", "bulk"] = "project"
        if suite_id is not None:
            suite = await self._suites.get_by_id(suite_id)
            if suite is None or suite.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Suite not found in project."
                )
            rows = [(c, sn) for c, sn in rows if c.suite_id == suite_id]
            suite_name = suite.name
            scope = "suite"
        elif case_ids is not None:
            allowed = set(case_ids)
            rows = [(c, sn) for c, sn in rows if c.id in allowed]
            scope = "single" if len(rows) == 1 else "bulk"
        return build_json_export_bundle(
            scope=scope,
            project_key=project.key,
            rows=rows,
            suite_name=suite_name,
        )

    async def export_json_single(self, *, user: User, case_id: uuid.UUID) -> JsonExportBundle:
        case = await self._cases.get_by_id(case_id)
        if case is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found."
            )
        project = await self._projects.get_project_authorized(user=user, project_id=case.project_id)
        suite_name: str | None = None
        if case.suite_id is not None:
            suite = await self._suites.get_by_id(case.suite_id)
            suite_name = suite.name if suite else None
        return build_json_export_bundle(
            scope="single",
            project_key=project.key,
            rows=[(case, suite_name)],
            suite_name=suite_name,
        )

    async def export_json_suite(self, *, user: User, suite_id: uuid.UUID) -> JsonExportBundle:
        suite = await self._suites.get_by_id(suite_id)
        if suite is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Suite not found.")
        return await self.export_json_project(
            user=user, project_id=suite.project_id, suite_id=suite.id
        )

    async def preview_json_import(
        self, *, user: User, project_id: uuid.UUID, raw_bytes: bytes
    ) -> JsonImportPreviewResult:
        await self._projects.ensure_project_write_access(user=user, project_id=project_id)
        existing_keys, existing_codes = await self._load_existing_dup_index(project_id)
        try:
            _, preview = validate_import_payload(
                raw_bytes=raw_bytes,
                existing_keys=existing_keys,
                existing_codes=existing_codes,
            )
        except ValueError as exc:
            code = (
                status.HTTP_413_CONTENT_TOO_LARGE
                if "exceeds the" in str(exc) and "MiB" in str(exc)
                else status.HTTP_400_BAD_REQUEST
            )
            raise HTTPException(status_code=code, detail=str(exc)) from exc
        return preview

    async def import_json(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        raw_bytes: bytes,
        atomic: bool = True,
        duplicate_strategy: Literal["skip", "create_new"] = "skip",
    ) -> tuple[bool, JsonImportResult]:
        """Validate and import versioned JSON test cases.

        Returns (ok, result). When atomic=True and any entry is invalid, performs zero DB writes.
        """
        project = await self._projects.ensure_project_write_access(user=user, project_id=project_id)
        existing_keys, existing_codes = await self._load_existing_dup_index(project_id)
        try:
            prepared, preview = validate_import_payload(
                raw_bytes=raw_bytes,
                existing_keys=existing_keys,
                existing_codes=existing_codes,
            )
        except ValueError as exc:
            http_status = (
                status.HTTP_413_CONTENT_TOO_LARGE
                if "exceeds the" in str(exc) and "MiB" in str(exc)
                else status.HTTP_400_BAD_REQUEST
            )
            raise HTTPException(status_code=http_status, detail=str(exc)) from exc

        if atomic and preview.invalid_count > 0:
            return (
                False,
                JsonImportResult(
                    atomic=True,
                    duplicate_strategy=duplicate_strategy,
                    imported_count=0,
                    skipped_count=0,
                    failed_count=preview.invalid_count,
                    warnings=preview.warnings,
                    errors=preview.errors,
                ),
            )

        created_codes: list[str] = []
        skipped_titles: list[str] = []
        try:
            for dto, step_dtos, clean_req, row_status in prepared:
                if row_status == "duplicate" and duplicate_strategy == "skip":
                    skipped_titles.append(dto.title)
                    continue

                suite_id: uuid.UUID | None = None
                if dto.suite.strip():
                    existing_suite = await self._suites.get_by_name(project.id, dto.suite.strip())
                    if existing_suite is None:
                        existing_suite = await self._suites.create(
                            project_id=project.id,
                            name=dto.suite.strip(),
                            description="Created automatically during JSON import.",
                            created_by=user.id,
                        )
                    suite_id = existing_suite.id

                exec_type = (
                    dto.execution_type.value
                    if dto.execution_type is not None
                    else (
                        ExecutionType.MANUAL.value
                        if dto.type == TestCaseType.MANUAL
                        else ExecutionType.AUTOMATED.value
                    )
                )
                code = await self._cases.next_code(project_id=project.id, project_key=project.key)
                await self._cases.create(
                    project_id=project.id,
                    suite_id=suite_id,
                    code=code,
                    title=dto.title,
                    description=dto.description,
                    case_type=dto.type.value,
                    category=dto.category.value,
                    execution_type=exec_type,
                    priority=dto.priority.value,
                    status=dto.status.value,
                    tags=list(dto.tags),
                    source=TestSource.MANUAL.value,
                    preconditions=dto.preconditions,
                    expected_result=dto.expected_result,
                    request_config=scrub_secrets(clean_req) if clean_req is not None else None,
                    created_by=user.id,
                    steps=step_dtos,
                )
                created_codes.append(code)

            await self._logs.record(
                user_id=user.id,
                action="test_case.json_imported",
                entity_type="project",
                entity_id=project.id,
                metadata={
                    "imported": len(created_codes),
                    "skipped": len(skipped_titles),
                    "failed": preview.invalid_count,
                    "atomic": atomic,
                    "duplicate_strategy": duplicate_strategy,
                },
            )
            await self._session.commit()
        except Exception:
            await self._session.rollback()
            raise

        return (
            True,
            JsonImportResult(
                atomic=atomic,
                duplicate_strategy=duplicate_strategy,
                imported_count=len(created_codes),
                skipped_count=len(skipped_titles),
                failed_count=preview.invalid_count,
                warnings=preview.warnings,
                errors=preview.errors,
                created_codes=created_codes,
                skipped_titles=skipped_titles,
            ),
        )

    async def import_csv(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        csv_text: str,
    ) -> CsvImportResult:
        project = await self._projects.ensure_project_write_access(user=user, project_id=project_id)
        if len(csv_text.encode("utf-8")) > MAX_IMPORT_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"CSV file exceeds the {MAX_IMPORT_BYTES // (1024 * 1024)} MiB limit.",
            )
        reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
        if not reader.fieldnames or "title" not in [f.strip().lower() for f in reader.fieldnames]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV must include a header row containing at least the 'title' column.",
            )

        errors: list[CsvImportError] = []
        created_codes: list[str] = []
        valid_types = {e.value for e in TestCaseType}
        valid_categories = {e.value for e in TestCategory}
        valid_exec = {e.value for e in ExecutionType}
        valid_priorities = {e.value for e in TestPriority}
        valid_statuses = {e.value for e in TestStatus}

        for row_num, raw_row in enumerate(reader, start=2):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items()}
            title = row.get("title", "")
            if len(title) < 2:
                errors.append(CsvImportError(row=row_num, message="Missing or too-short 'title'."))
                continue

            case_type = row.get("type") or TestCaseType.MANUAL.value
            category = row.get("category") or TestCategory.FUNCTIONAL.value
            execution_type = row.get("execution_type") or (
                ExecutionType.MANUAL.value
                if case_type == TestCaseType.MANUAL.value
                else ExecutionType.AUTOMATED.value
            )
            priority = row.get("priority") or TestPriority.MEDIUM.value
            case_status = row.get("status") or TestStatus.ACTIVE.value

            if case_type not in valid_types:
                errors.append(CsvImportError(row=row_num, message=f"Invalid type '{case_type}'."))
                continue
            if category not in valid_categories:
                errors.append(
                    CsvImportError(row=row_num, message=f"Invalid category '{category}'.")
                )
                continue
            if execution_type not in valid_exec:
                errors.append(
                    CsvImportError(
                        row=row_num,
                        message=f"Invalid execution_type '{execution_type}'.",
                    )
                )
                continue
            if priority not in valid_priorities:
                errors.append(
                    CsvImportError(row=row_num, message=f"Invalid priority '{priority}'.")
                )
                continue
            if case_status not in valid_statuses:
                errors.append(
                    CsvImportError(row=row_num, message=f"Invalid status '{case_status}'.")
                )
                continue

            suite_id: uuid.UUID | None = None
            suite_label = row.get("suite", "")
            if suite_label:
                existing_suite = await self._suites.get_by_name(project.id, suite_label)
                if existing_suite is None:
                    existing_suite = await self._suites.create(
                        project_id=project.id,
                        name=suite_label,
                        description="Created automatically during CSV import.",
                        created_by=user.id,
                    )
                suite_id = existing_suite.id

            parsed_steps: list[TestStepDTO] = []
            raw_steps = row.get("steps", "")
            if raw_steps:
                for idx, chunk in enumerate(raw_steps.split("|"), start=1):
                    parts = [p.strip() for p in chunk.split(":")]
                    if parts[0]:
                        parsed_steps.append(
                            TestStepDTO(
                                step_order=idx,
                                action=parts[0][:48],
                                selector=parts[1] if len(parts) > 1 else "",
                                input_value=parts[2] if len(parts) > 2 else "",
                                expected_value=parts[3] if len(parts) > 3 else "",
                            )
                        )

            code = await self._cases.next_code(project_id=project.id, project_key=project.key)
            tags = [t.strip() for t in row.get("tags", "").split(",") if t.strip()]
            await self._cases.create(
                project_id=project.id,
                suite_id=suite_id,
                code=code,
                title=title,
                description="",
                case_type=case_type,
                category=category,
                execution_type=execution_type,
                priority=priority,
                status=case_status,
                tags=tags,
                source=TestSource.MANUAL.value,
                preconditions=row.get("preconditions", ""),
                expected_result=row.get("expected_result", ""),
                request_config=None,
                created_by=user.id,
                steps=parsed_steps,
            )
            created_codes.append(code)

        await self._logs.record(
            user_id=user.id,
            action="test_case.csv_imported",
            entity_type="project",
            entity_id=project.id,
            metadata={"imported": len(created_codes), "failed": len(errors)},
        )
        await self._session.commit()
        return CsvImportResult(
            imported_count=len(created_codes),
            failed_count=len(errors),
            errors=errors,
            created_codes=created_codes,
        )

    async def _validate_suite(
        self,
        project_id: uuid.UUID,
        suite_id: uuid.UUID | None,
    ) -> str | None:
        if suite_id is None:
            return None
        suite = await self._suites.get_by_id(suite_id)
        if suite is None or suite.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced test suite was not found in this project.",
            )
        return suite.name
