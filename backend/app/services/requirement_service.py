"""Domain service & pure RTM metrics engine for Requirements & Traceability Matrix."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.defect import Defect
from app.models.enums import (
    RequirementCategory,
    RequirementMoscow,
    RequirementStatus,
    TestPriority,
)
from app.models.execution import TestResult, TestRun
from app.models.requirement import Requirement, RequirementTestCaseLink
from app.models.testing import TestCase
from app.models.user import User
from app.repositories.requirement_repo import RequirementRepository
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.analytics import MetricDefinition
from app.schemas.requirement import (
    CoverageStatus,
    LinkedTestCaseSummary,
    RequirementCreateRequest,
    RequirementRead,
    RequirementUpdateRequest,
    TraceabilityMatrixRead,
    TraceabilityRowRead,
    TraceabilitySummaryRead,
    TraceDefectRead,
    TraceExecutionResultRead,
    TraceTestCaseRead,
    VerificationStatus,
)
from app.services.project_service import ProjectService

UNRESOLVED_DEFECT_STATUSES = frozenset({"new", "open", "in_progress", "retest", "reopened"})

RTM_METRIC_DEFINITIONS: tuple[MetricDefinition, ...] = (
    MetricDefinition(
        key="requirements_test_design_coverage_pct",
        label="Requirements Test-Design Coverage",
        formula=(
            "(active requirements with >= 1 linked test case / total active requirements) * 100; "
            "denominator excludes status = 'deprecated'; null if denominator = 0."
        ),
    ),
    MetricDefinition(
        key="requirements_execution_coverage_pct",
        label="Requirements Execution Coverage",
        formula=(
            "(active requirements with >= 1 linked test case executed / "
            "total active requirements) * 100; "
            "denominator excludes status = 'deprecated'; null if denominator = 0."
        ),
    ),
    MetricDefinition(
        key="requirements_verification_coverage_pct",
        label="Requirements Verification Coverage",
        formula=(
            "(active requirements where ALL linked test cases' latest result = 'passed' "
            "AND 0 unresolved linked defects / total active requirements) * 100; "
            "a linked test case alone NEVER verifies a requirement."
        ),
    ),
    MetricDefinition(
        key="untested_requirements_count",
        label="Untested Requirements",
        formula="Count of active requirements with 0 linked test cases.",
    ),
    MetricDefinition(
        key="failing_requirements_count",
        label="Requirements With Failing Tests",
        formula=(
            "Count of active requirements with >= 1 linked test case whose latest "
            "execution result is 'failed' or 'error'."
        ),
    ),
    MetricDefinition(
        key="unresolved_defect_requirements_count",
        label="Requirements With Unresolved Defects",
        formula=(
            "Count of active requirements linked (via test_case_id, test_result_id, "
            "or test_run_id) to >= 1 defect in status: new, open, in_progress, retest, or reopened."
        ),
    ),
)


def classify_requirement_status(
    *,
    linked_cases_count: int,
    executed_cases_count: int,
    latest_statuses: list[str],
    has_unresolved_defect: bool,
) -> tuple[CoverageStatus, VerificationStatus]:
    """Classify coverage and strict verification status for a single requirement.

    Invariant: A requirement is NEVER marked ``verified`` merely because a test case
    exists. Every linked test case must have a latest result of ``passed`` AND there
    must be zero unresolved linked defects.
    """
    if linked_cases_count == 0:
        return "untested", "untested"

    if executed_cases_count == 0:
        return "linked_not_executed", "not_executed"

    coverage: CoverageStatus = (
        "fully_executed" if executed_cases_count == linked_cases_count else "partially_executed"
    )

    if any(st in {"failed", "error"} for st in latest_statuses):
        return coverage, "failing"

    if has_unresolved_defect or any(st == "blocked" for st in latest_statuses):
        return coverage, "blocked_by_defect"

    if (
        executed_cases_count == linked_cases_count
        and len(latest_statuses) == linked_cases_count
        and all(st == "passed" for st in latest_statuses)
    ):
        return coverage, "verified"

    if any(st == "passed" for st in latest_statuses):
        return coverage, "partially_verified"

    return coverage, "skipped"


def _execution_summary_label(latest_statuses: list[str], linked_count: int) -> str:
    if linked_count == 0:
        return "No tests linked"
    if not latest_statuses:
        return f"0/{linked_count} executed"
    passed = sum(1 for s in latest_statuses if s == "passed")
    failed = sum(1 for s in latest_statuses if s in {"failed", "error"})
    blocked = sum(1 for s in latest_statuses if s == "blocked")
    skipped = sum(1 for s in latest_statuses if s == "skipped")
    parts = [f"{len(latest_statuses)}/{linked_count} exec"]
    if passed:
        parts.append(f"{passed} passed")
    if failed:
        parts.append(f"{failed} failed")
    if blocked:
        parts.append(f"{blocked} blocked")
    if skipped:
        parts.append(f"{skipped} skipped")
    return " · ".join(parts)


def _to_requirement_read(
    req: Requirement,
    owner_name: str | None,
    linked_cases: list[TestCase],
) -> RequirementRead:
    summaries = [
        LinkedTestCaseSummary(
            id=tc.id,
            code=tc.code,
            title=tc.title,
            type=tc.type,
            execution_type=tc.execution_type,
            priority=tc.priority,
            status=tc.status,
        )
        for tc in linked_cases
    ]
    return RequirementRead(
        id=req.id,
        project_id=req.project_id,
        code=req.code,
        title=req.title,
        description=req.description,
        category=RequirementCategory(req.category),
        acceptance_criteria=req.acceptance_criteria,
        priority=TestPriority(req.priority),
        moscow=RequirementMoscow(req.moscow),
        status=RequirementStatus(req.status),
        version=req.version,
        owner_id=req.owner_id,
        owner_name=owner_name,
        created_by=req.created_by,
        linked_test_case_count=len(summaries),
        linked_test_cases=summaries,
        created_at=req.created_at,
        updated_at=req.updated_at,
    )


def _pct(num: int, denom: int) -> float | None:
    return round((num / denom) * 100.0, 1) if denom > 0 else None


async def compute_portfolio_rtm_summary(
    session: AsyncSession,
    project_ids: list[uuid.UUID],
) -> TraceabilitySummaryRead:
    """Compute exact RTM portfolio metrics across the given accessible project IDs."""
    denom_note = (
        "Denominator = active requirements (excluding status = 'deprecated'). "
        "Percentages return null/N/A when denominator is 0."
    )
    if not project_ids:
        return TraceabilitySummaryRead(
            total_requirements=0,
            deprecated_count=0,
            wont_have_count=0,
            with_linked_tests_count=0,
            executed_requirements_count=0,
            verified_requirements_count=0,
            untested_requirements_count=0,
            failing_requirements_count=0,
            unresolved_defect_requirements_count=0,
            test_design_coverage_pct=None,
            execution_coverage_pct=None,
            verification_coverage_pct=None,
            denominator_note=denom_note,
        )

    reqs = list(
        (await session.execute(select(Requirement).where(Requirement.project_id.in_(project_ids))))
        .scalars()
        .all()
    )
    deprecated_count = sum(1 for r in reqs if r.status == RequirementStatus.DEPRECATED.value)
    active_reqs = [r for r in reqs if r.status != RequirementStatus.DEPRECATED.value]
    wont_have_count = sum(1 for r in active_reqs if r.moscow == RequirementMoscow.WONT_HAVE.value)
    denom = len(active_reqs)

    if denom == 0:
        return TraceabilitySummaryRead(
            total_requirements=0,
            deprecated_count=deprecated_count,
            wont_have_count=0,
            with_linked_tests_count=0,
            executed_requirements_count=0,
            verified_requirements_count=0,
            untested_requirements_count=0,
            failing_requirements_count=0,
            unresolved_defect_requirements_count=0,
            test_design_coverage_pct=None,
            execution_coverage_pct=None,
            verification_coverage_pct=None,
            denominator_note=denom_note,
        )

    active_ids = [r.id for r in active_reqs]
    link_rows = (
        await session.execute(
            select(
                RequirementTestCaseLink.requirement_id, RequirementTestCaseLink.test_case_id
            ).where(RequirementTestCaseLink.requirement_id.in_(active_ids))
        )
    ).all()
    case_ids_by_req: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    all_case_ids: set[uuid.UUID] = set()
    for rid, cid in link_rows:
        case_ids_by_req[rid].append(cid)
        all_case_ids.add(cid)

    latest_by_case: dict[uuid.UUID, tuple[str, uuid.UUID, uuid.UUID]] = {}
    if all_case_ids:
        res_rows = (
            await session.execute(
                select(
                    TestResult.test_case_id,
                    TestResult.status,
                    TestResult.id,
                    TestResult.test_run_id,
                )
                .where(TestResult.test_case_id.in_(list(all_case_ids)))
                .order_by(TestResult.executed_at.desc())
            )
        ).all()
        for tc_id, st, res_id, run_id in res_rows:
            if tc_id is not None and tc_id not in latest_by_case:
                latest_by_case[tc_id] = (st, res_id, run_id)

    defect_rows = (
        await session.execute(
            select(
                Defect.test_case_id,
                Defect.test_result_id,
                Defect.test_run_id,
                Defect.status,
            ).where(Defect.project_id.in_(project_ids))
        )
    ).all()
    unresolved_by_case: set[uuid.UUID] = set()
    unresolved_by_result: set[uuid.UUID] = set()
    for dtc_id, dres_id, _run_id, dst in defect_rows:
        if dst not in UNRESOLVED_DEFECT_STATUSES:
            continue
        if dtc_id is not None:
            unresolved_by_case.add(dtc_id)
        if dres_id is not None:
            unresolved_by_result.add(dres_id)

    with_linked = executed = verified = untested = failing = unresolved_req = 0
    for req in active_reqs:
        cids = case_ids_by_req.get(req.id, [])
        if cids:
            with_linked += 1
        latest_statuses = [latest_by_case[c][0] for c in cids if c in latest_by_case]
        if latest_statuses:
            executed += 1
        has_unresolved = any(
            (c in unresolved_by_case)
            or (c in latest_by_case and latest_by_case[c][1] in unresolved_by_result)
            for c in cids
        )
        if has_unresolved:
            unresolved_req += 1
        _, ver = classify_requirement_status(
            linked_cases_count=len(cids),
            executed_cases_count=len(latest_statuses),
            latest_statuses=latest_statuses,
            has_unresolved_defect=has_unresolved,
        )
        if ver == "untested":
            untested += 1
        elif ver == "failing":
            failing += 1
        elif ver == "verified":
            verified += 1

    return TraceabilitySummaryRead(
        total_requirements=denom,
        deprecated_count=deprecated_count,
        wont_have_count=wont_have_count,
        with_linked_tests_count=with_linked,
        executed_requirements_count=executed,
        verified_requirements_count=verified,
        untested_requirements_count=untested,
        failing_requirements_count=failing,
        unresolved_defect_requirements_count=unresolved_req,
        test_design_coverage_pct=_pct(with_linked, denom),
        execution_coverage_pct=_pct(executed, denom),
        verification_coverage_pct=_pct(verified, denom),
        denominator_note=denom_note,
    )


class RequirementService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._projects = ProjectService(session)
        self._reqs = RequirementRepository(session)
        self._logs = ActivityLogRepository(session)

    async def _validate_owner(self, owner_id: uuid.UUID | None) -> None:
        if owner_id is None:
            return
        user = await self._session.get(User, owner_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assigned owner user does not exist or is inactive.",
            )

    async def _validate_same_project_cases(
        self, project_id: uuid.UUID, test_case_ids: list[uuid.UUID]
    ) -> list[TestCase]:
        if not test_case_ids:
            return []
        unique_ids = list(dict.fromkeys(test_case_ids))
        cases = list(
            (await self._session.execute(select(TestCase).where(TestCase.id.in_(unique_ids))))
            .scalars()
            .all()
        )
        if len(cases) != len(unique_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more test cases were not found.",
            )
        if any(tc.project_id != project_id for tc in cases):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot link test cases belonging to a different project.",
            )
        return cases

    async def list_requirements(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        category: str | None = None,
        moscow: str | None = None,
        status_filter: str | None = None,
        priority: str | None = None,
        owner_id: uuid.UUID | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[RequirementRead], int]:
        await self._projects.get_project_authorized(user=user, project_id=project_id)
        rows, total = await self._reqs.list_by_project(
            project_id=project_id,
            category=category,
            moscow=moscow,
            status_filter=status_filter,
            priority=priority,
            owner_id=owner_id,
            search=search,
            offset=(page - 1) * page_size,
            limit=page_size,
        )
        cases_map = await self._reqs.list_linked_cases_map([r.id for r, _ in rows])
        items = [
            _to_requirement_read(req, owner_name, cases_map.get(req.id, []))
            for req, owner_name in rows
        ]
        return items, total

    async def get_requirement_authorized(
        self, *, user: User, requirement_id: uuid.UUID
    ) -> RequirementRead:
        req = await self._reqs.get_by_id(requirement_id)
        if req is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found."
            )
        await self._projects.get_project_authorized(user=user, project_id=req.project_id)
        owner_name = None
        if req.owner_id is not None:
            owner = await self._session.get(User, req.owner_id)
            owner_name = owner.full_name if owner else None
        cases_map = await self._reqs.list_linked_cases_map([req.id])
        return _to_requirement_read(req, owner_name, cases_map.get(req.id, []))

    async def create_requirement(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        payload: RequirementCreateRequest,
    ) -> RequirementRead:
        project = await self._projects.ensure_project_write_access(user=user, project_id=project_id)
        await self._validate_owner(payload.owner_id)
        await self._validate_same_project_cases(project_id, payload.test_case_ids)

        code = payload.code or await self._reqs.next_code(
            project_id, project.key, payload.category.value
        )
        existing = await self._reqs.get_by_code(project_id, code)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Requirement code '{code}' already exists in this project.",
            )

        req = Requirement(
            project_id=project_id,
            code=code,
            title=payload.title,
            description=payload.description.strip(),
            category=payload.category.value,
            acceptance_criteria=payload.acceptance_criteria.strip(),
            priority=payload.priority.value,
            moscow=payload.moscow.value,
            status=payload.status.value,
            version=payload.version,
            owner_id=payload.owner_id or user.id,
            created_by=user.id,
        )
        self._session.add(req)
        await self._session.flush()

        if payload.test_case_ids:
            await self._reqs.add_links(
                requirement_id=req.id,
                test_case_ids=payload.test_case_ids,
                linked_by=user.id,
            )

        await self._logs.record(
            user_id=user.id,
            action="requirement.created",
            entity_type="requirement",
            entity_id=req.id,
            metadata={"code": req.code, "project_id": str(project_id)},
        )
        await self._session.commit()
        return await self.get_requirement_authorized(user=user, requirement_id=req.id)

    async def update_requirement(
        self,
        *,
        user: User,
        requirement_id: uuid.UUID,
        payload: RequirementUpdateRequest,
    ) -> RequirementRead:
        req = await self._reqs.get_by_id(requirement_id)
        if req is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found."
            )
        await self._projects.ensure_project_write_access(user=user, project_id=req.project_id)

        if payload.code is not None and payload.code != req.code:
            clash = await self._reqs.get_by_code(req.project_id, payload.code)
            if clash is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Requirement code '{payload.code}' already exists in this project.",
                )
            req.code = payload.code
        if payload.owner_id is not None:
            await self._validate_owner(payload.owner_id)
            req.owner_id = payload.owner_id
        elif "owner_id" in payload.model_fields_set:
            req.owner_id = None

        if payload.title is not None:
            req.title = payload.title.strip()
        if payload.description is not None:
            req.description = payload.description.strip()
        if payload.category is not None:
            req.category = payload.category.value
        if payload.acceptance_criteria is not None:
            req.acceptance_criteria = payload.acceptance_criteria.strip()
        if payload.priority is not None:
            req.priority = payload.priority.value
        if payload.moscow is not None:
            req.moscow = payload.moscow.value
        if payload.status is not None:
            req.status = payload.status.value
        if payload.version is not None:
            req.version = payload.version.strip()

        await self._logs.record(
            user_id=user.id,
            action="requirement.updated",
            entity_type="requirement",
            entity_id=req.id,
            metadata={"code": req.code, "version": req.version, "status": req.status},
        )
        await self._session.commit()
        return await self.get_requirement_authorized(user=user, requirement_id=req.id)

    async def delete_requirement(self, *, user: User, requirement_id: uuid.UUID) -> None:
        req = await self._reqs.get_by_id(requirement_id)
        if req is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found."
            )
        await self._projects.ensure_project_write_access(user=user, project_id=req.project_id)
        await self._logs.record(
            user_id=user.id,
            action="requirement.deleted",
            entity_type="requirement",
            entity_id=req.id,
            metadata={"code": req.code},
        )
        await self._reqs.delete(req)
        await self._session.commit()

    async def link_test_cases(
        self,
        *,
        user: User,
        requirement_id: uuid.UUID,
        test_case_ids: list[uuid.UUID],
    ) -> RequirementRead:
        req = await self._reqs.get_by_id(requirement_id)
        if req is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found."
            )
        await self._projects.ensure_project_write_access(user=user, project_id=req.project_id)
        await self._validate_same_project_cases(req.project_id, test_case_ids)
        added = await self._reqs.add_links(
            requirement_id=req.id,
            test_case_ids=test_case_ids,
            linked_by=user.id,
        )
        await self._logs.record(
            user_id=user.id,
            action="requirement.test_cases_linked",
            entity_type="requirement",
            entity_id=req.id,
            metadata={"code": req.code, "added_count": added},
        )
        await self._session.commit()
        return await self.get_requirement_authorized(user=user, requirement_id=req.id)

    async def unlink_test_case(
        self,
        *,
        user: User,
        requirement_id: uuid.UUID,
        test_case_id: uuid.UUID,
    ) -> None:
        req = await self._reqs.get_by_id(requirement_id)
        if req is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found."
            )
        await self._projects.ensure_project_write_access(user=user, project_id=req.project_id)
        removed = await self._reqs.remove_link(requirement_id, test_case_id)
        if not removed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Traceability link not found."
            )
        await self._logs.record(
            user_id=user.id,
            action="requirement.test_case_unlinked",
            entity_type="requirement",
            entity_id=req.id,
            metadata={"code": req.code, "test_case_id": str(test_case_id)},
        )
        await self._session.commit()

    async def list_for_test_case(self, *, user: User, case_id: uuid.UUID) -> list[RequirementRead]:
        tc = await self._session.get(TestCase, case_id)
        if tc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found."
            )
        await self._projects.get_project_authorized(user=user, project_id=tc.project_id)
        rows = await self._reqs.list_requirements_for_case(case_id)
        cases_map = await self._reqs.list_linked_cases_map([r.id for r, _ in rows])
        return [
            _to_requirement_read(r, owner_name, cases_map.get(r.id, [])) for r, owner_name in rows
        ]

    async def sync_for_test_case(
        self, *, user: User, case_id: uuid.UUID, requirement_ids: list[uuid.UUID]
    ) -> list[RequirementRead]:
        tc = await self._session.get(TestCase, case_id)
        if tc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found."
            )
        await self._projects.ensure_project_write_access(user=user, project_id=tc.project_id)

        unique_rids = list(dict.fromkeys(requirement_ids))
        if unique_rids:
            reqs = list(
                (
                    await self._session.execute(
                        select(Requirement).where(Requirement.id.in_(unique_rids))
                    )
                )
                .scalars()
                .all()
            )
            if len(reqs) != len(unique_rids):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="One or more requirements were not found.",
                )
            if any(r.project_id != tc.project_id for r in reqs):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot link requirements from a different project.",
                )

        await self._reqs.sync_requirements_for_case(
            test_case_id=case_id,
            requirement_ids=unique_rids,
            linked_by=user.id,
        )
        await self._logs.record(
            user_id=user.id,
            action="test_case.requirements_synced",
            entity_type="test_case",
            entity_id=tc.id,
            metadata={"code": tc.code, "requirement_count": len(unique_rids)},
        )
        await self._session.commit()
        return await self.list_for_test_case(user=user, case_id=case_id)

    async def build_traceability_matrix(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        category: str | None = None,
        moscow: str | None = None,
        status_filter: str | None = None,
        priority: str | None = None,
        coverage_filter: str | None = None,
        verification_filter: str | None = None,
        search: str | None = None,
    ) -> TraceabilityMatrixRead:
        project = await self._projects.get_project_authorized(user=user, project_id=project_id)

        # Fetch all requirements for this project to compute accurate unfiltered summary KPIs
        all_rows, _ = await self._reqs.list_by_project(
            project_id=project_id,
            offset=0,
            limit=1000,
        )
        all_req_ids = [r.id for r, _ in all_rows]
        cases_map = await self._reqs.list_linked_cases_map(all_req_ids)
        all_case_ids = list({tc.id for cases in cases_map.values() for tc in cases})

        # Latest TestResult + TestRun per linked TestCase
        latest_result_map: dict[uuid.UUID, TraceExecutionResultRead] = {}
        if all_case_ids:
            res_stmt = (
                select(TestResult, TestRun)
                .join(TestRun, TestResult.test_run_id == TestRun.id)
                .where(TestResult.test_case_id.in_(all_case_ids))
                .order_by(TestResult.executed_at.desc())
            )
            for res, run in (await self._session.execute(res_stmt)).all():
                if res.test_case_id is not None and res.test_case_id not in latest_result_map:
                    latest_result_map[res.test_case_id] = TraceExecutionResultRead(
                        id=res.id,
                        test_run_id=run.id,
                        run_name=run.name,
                        run_status=run.status,
                        status=res.status,
                        duration_ms=int(res.duration_ms or 0),
                        executed_at=res.executed_at,
                        error_message=res.error_message,
                    )

        # Defects linked to project test cases / results
        defect_rows = list(
            (
                await self._session.execute(
                    select(Defect)
                    .where(Defect.project_id == project_id)
                    .order_by(Defect.created_at.desc())
                )
            )
            .scalars()
            .all()
        )
        defects_by_case: dict[uuid.UUID, list[TraceDefectRead]] = defaultdict(list)
        defects_by_result: dict[uuid.UUID, list[TraceDefectRead]] = defaultdict(list)
        for d in defect_rows:
            dto = TraceDefectRead(
                id=d.id,
                code=d.code,
                title=d.title,
                severity=d.severity,
                priority=d.priority,
                status=d.status,
                is_unresolved=d.status in UNRESOLVED_DEFECT_STATUSES,
                test_case_id=d.test_case_id,
                test_run_id=d.test_run_id,
                test_result_id=d.test_result_id,
            )
            if d.test_case_id is not None:
                defects_by_case[d.test_case_id].append(dto)
            if d.test_result_id is not None:
                defects_by_result[d.test_result_id].append(dto)

        # Build matrix rows + compute exact project summary (excluding deprecated from denominator)
        deprecated_count = wont_have_count = 0
        with_linked = executed = verified = untested = failing = unresolved_req = 0
        active_total = 0
        matrix_rows: list[TraceabilityRowRead] = []

        for req, owner_name in all_rows:
            linked_cases = cases_map.get(req.id, [])
            trace_cases: list[TraceTestCaseRead] = []
            seen_defect_ids: set[uuid.UUID] = set()
            req_defects: list[TraceDefectRead] = []
            latest_statuses: list[str] = []

            for tc in linked_cases:
                latest_res = latest_result_map.get(tc.id)
                if latest_res is not None:
                    latest_statuses.append(latest_res.status)
                tc_defects: list[TraceDefectRead] = []
                tc_seen: set[uuid.UUID] = set()
                for def_item in defects_by_case.get(tc.id, []):
                    if def_item.id not in tc_seen:
                        tc_seen.add(def_item.id)
                        tc_defects.append(def_item)
                if latest_res is not None:
                    for def_item in defects_by_result.get(latest_res.id, []):
                        if def_item.id not in tc_seen:
                            tc_seen.add(def_item.id)
                            tc_defects.append(def_item)
                for def_item in tc_defects:
                    if def_item.id not in seen_defect_ids:
                        seen_defect_ids.add(def_item.id)
                        req_defects.append(def_item)
                trace_cases.append(
                    TraceTestCaseRead(
                        id=tc.id,
                        code=tc.code,
                        title=tc.title,
                        type=tc.type,
                        execution_type=tc.execution_type,
                        priority=tc.priority,
                        status=tc.status,
                        latest_result=latest_res,
                        defects=tc_defects,
                    )
                )

            has_unresolved = any(d.is_unresolved for d in req_defects)
            cov_status, ver_status = classify_requirement_status(
                linked_cases_count=len(linked_cases),
                executed_cases_count=len(latest_statuses),
                latest_statuses=latest_statuses,
                has_unresolved_defect=has_unresolved,
            )

            if req.status == RequirementStatus.DEPRECATED.value:
                deprecated_count += 1
            else:
                active_total += 1
                if req.moscow == RequirementMoscow.WONT_HAVE.value:
                    wont_have_count += 1
                if linked_cases:
                    with_linked += 1
                if latest_statuses:
                    executed += 1
                if has_unresolved:
                    unresolved_req += 1
                if ver_status == "untested":
                    untested += 1
                elif ver_status == "failing":
                    failing += 1
                elif ver_status == "verified":
                    verified += 1

            matrix_rows.append(
                TraceabilityRowRead(
                    requirement_id=req.id,
                    project_id=req.project_id,
                    code=req.code,
                    title=req.title,
                    description=req.description,
                    category=RequirementCategory(req.category),
                    acceptance_criteria=req.acceptance_criteria,
                    priority=TestPriority(req.priority),
                    moscow=RequirementMoscow(req.moscow),
                    status=RequirementStatus(req.status),
                    version=req.version,
                    owner_id=req.owner_id,
                    owner_name=owner_name,
                    linked_test_cases=trace_cases,
                    linked_defects=req_defects,
                    latest_execution_summary=_execution_summary_label(
                        latest_statuses, len(linked_cases)
                    ),
                    coverage_status=cov_status,
                    verification_status=ver_status,
                )
            )

        # Apply user-requested filters to matrix rows
        def _matches(row: TraceabilityRowRead) -> bool:
            if category and category != "all" and row.category.value != category:
                return False
            if moscow and moscow != "all" and row.moscow.value != moscow:
                return False
            if status_filter and status_filter != "all" and row.status.value != status_filter:
                return False
            if priority and priority != "all" and row.priority.value != priority:
                return False
            if (
                coverage_filter
                and coverage_filter != "all"
                and row.coverage_status != coverage_filter
            ):
                return False
            if (
                verification_filter
                and verification_filter != "all"
                and row.verification_status != verification_filter
            ):
                return False
            if search and search.strip():
                q = search.strip().lower()
                haystack: list[Any] = [
                    row.code,
                    row.title,
                    row.description,
                    row.acceptance_criteria,
                    *[tc.code for tc in row.linked_test_cases],
                    *[tc.title for tc in row.linked_test_cases],
                    *[d.code for d in row.linked_defects],
                ]
                if not any(q in str(part).lower() for part in haystack):
                    return False
            return True

        filtered_rows = [row for row in matrix_rows if _matches(row)]

        summary = TraceabilitySummaryRead(
            total_requirements=active_total,
            deprecated_count=deprecated_count,
            wont_have_count=wont_have_count,
            with_linked_tests_count=with_linked,
            executed_requirements_count=executed,
            verified_requirements_count=verified,
            untested_requirements_count=untested,
            failing_requirements_count=failing,
            unresolved_defect_requirements_count=unresolved_req,
            test_design_coverage_pct=_pct(with_linked, active_total),
            execution_coverage_pct=_pct(executed, active_total),
            verification_coverage_pct=_pct(verified, active_total),
            denominator_note=(
                "Denominator = active requirements (excluding status = 'deprecated'). "
                "Percentages return null/N/A when denominator is 0."
            ),
        )

        return TraceabilityMatrixRead(
            project_id=project.id,
            project_key=project.key,
            project_name=project.name,
            generated_at=datetime.now(UTC),
            summary=summary,
            rows=filtered_rows,
            metric_definitions=list(RTM_METRIC_DEFINITIONS),
        )
