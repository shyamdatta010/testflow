"""Database-backed analytics aggregation service with transparent, exact metric formulas."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.executors.base import SUPPORTED_BROWSERS
from app.models.defect import Defect
from app.models.enums import UserRole
from app.models.execution import TestResult, TestRun
from app.models.project import Project, ProjectMember
from app.models.testing import TestCase, TestSuite
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsSummaryRead,
    DailyExecutionTrendPoint,
    DefectsBySeverityItem,
    MetricDefinition,
    ProjectQualityTrendPoint,
    RequirementsCoverageInfo,
)

OPEN_DEFECT_STATUSES = ("new", "open", "in_progress", "retest", "reopened")

METRIC_DEFINITIONS: tuple[MetricDefinition, ...] = (
    MetricDefinition(
        key="test_pass_percentage",
        label="Test Pass Percentage",
        formula="(passed / (passed + failed + error)) * 100; null if no tests executed.",
    ),
    MetricDefinition(
        key="failed_tests",
        label="Failed Tests",
        formula="Count of test_results with status = 'failed' (errors reported separately).",
    ),
    MetricDefinition(
        key="open_defects",
        label="Open Defects",
        formula="Defects in status: new, open, in_progress, retest, or reopened.",
    ),
    MetricDefinition(
        key="average_execution_duration_ms",
        label="Average Execution Duration",
        formula="Arithmetic mean of test_results.duration_ms over filtered executions.",
    ),
    MetricDefinition(
        key="execution_coverage_pct",
        label="Test Case Execution Coverage",
        formula="(distinct test_case_id executed / total test_cases) * 100.",
    ),
    MetricDefinition(
        key="automation_coverage_pct",
        label="Automation Coverage",
        formula="(test_cases with execution_type = 'automated' / total test_cases) * 100.",
    ),
    MetricDefinition(
        key="requirements_coverage",
        label="Requirements Verification Coverage",
        formula=(
            "(active requirements where ALL linked test cases' latest result = 'passed' "
            "AND 0 unresolved linked defects / total active requirements) * 100; "
            "excludes deprecated; null if 0 active requirements."
        ),
    ),
    MetricDefinition(
        key="requirements_test_design_coverage_pct",
        label="Requirements Test-Design Coverage",
        formula=(
            "(active requirements with >= 1 linked test case / total active requirements) * 100."
        ),
    ),
    MetricDefinition(
        key="requirements_execution_coverage_pct",
        label="Requirements Execution Coverage",
        formula=(
            "(active requirements with >= 1 linked test case executed / "
            "total active requirements) * 100."
        ),
    ),
)


def _date_bounds(
    date_from: date | None,
    date_to: date | None,
) -> tuple[datetime | None, datetime | None]:
    start_dt = datetime.combine(date_from, time.min, tzinfo=UTC) if date_from is not None else None
    end_dt = (
        datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=UTC)
        if date_to is not None
        else None
    )
    return start_dt, end_dt


async def get_accessible_projects(
    session: AsyncSession,
    user: User,
    project_id: uuid.UUID | None = None,
) -> list[Project]:
    if user.role == UserRole.ADMIN.value:
        stmt = select(Project)
    else:
        member_subq = select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)
        stmt = select(Project).where(
            or_(Project.created_by == user.id, Project.id.in_(member_subq))
        )
    if project_id is not None:
        stmt = stmt.where(Project.id == project_id)
    stmt = stmt.order_by(Project.created_at.desc())
    return list((await session.execute(stmt)).scalars().all())


def browser_metrics(rows: Iterable[tuple[str | None, str, int]]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, int]] = defaultdict(
        lambda: {"passed": 0, "failed": 0, "error": 0, "skipped": 0, "duration": 0}
    )
    for browser, status, duration in rows:
        if browser in SUPPORTED_BROWSERS and browser is not None:
            bucket = buckets[browser]
            bucket[status if status in ("passed", "failed", "skipped") else "error"] += 1
            bucket["duration"] += duration
    metrics = []
    for browser, bucket in sorted(buckets.items()):
        duration_sum = bucket.pop("duration")
        completed = bucket["passed"] + bucket["failed"] + bucket["error"]
        metrics.append(
            {
                "browser": browser,
                **bucket,
                "pass_pct": round(100 * bucket["passed"] / completed, 1) if completed else None,
                "avg_duration_ms": round(duration_sum / (completed + bucket["skipped"]), 1),
            }
        )
    return metrics


async def build_analytics_summary(
    *,
    session: AsyncSession,
    user: User,
    project_id: uuid.UUID | None = None,
    suite_id: uuid.UUID | None = None,
    category: str | None = None,
    status_filter: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> AnalyticsSummaryRead:
    if project_id is not None:
        from app.services.project_service import ProjectService

        await ProjectService(session).get_project_authorized(user=user, project_id=project_id)
    projects = await get_accessible_projects(session, user, project_id=project_id)
    project_ids = [p.id for p in projects]
    now = datetime.now(UTC)

    if not project_ids:
        return AnalyticsSummaryRead(
            generated_at=now,
            total_projects=0,
            total_test_cases=0,
            total_test_runs=0,
            total_test_executions=0,
            passed_tests=0,
            failed_tests=0,
            error_tests=0,
            skipped_tests=0,
            test_pass_percentage=None,
            open_defects=0,
            defects_by_severity=[
                DefectsBySeverityItem(severity=s, count=0)
                for s in ("critical", "high", "medium", "low")
            ],
            average_execution_duration_ms=0.0,
            execution_trends=[],
            project_quality_trends=[],
            requirements_coverage=RequirementsCoverageInfo(
                available=False,
                percentage=None,
                note=(
                    "Requirements traceability data is not yet configured; "
                    "no coverage score is fabricated."
                ),
                execution_coverage_pct=None,
                automation_coverage_pct=None,
            ),
            recent_results=[],
            metric_definitions=list(METRIC_DEFINITIONS),
        )

    start_dt, end_dt = _date_bounds(date_from, date_to)

    # Filtered test cases
    tc_filters: list[Any] = [TestCase.project_id.in_(project_ids)]
    if suite_id is not None:
        tc_filters.append(TestCase.suite_id == suite_id)
    if category and category != "all":
        tc_filters.append(TestCase.category == category)

    tc_rows = (
        await session.execute(
            select(TestCase.id, TestCase.project_id, TestCase.execution_type).where(*tc_filters)
        )
    ).all()
    total_cases = len(tc_rows)
    automated_cases = sum(1 for _, _, et in tc_rows if et == "automated")
    tc_count_by_project: dict[uuid.UUID, int] = defaultdict(int)
    for _, pid, _ in tc_rows:
        tc_count_by_project[pid] += 1

    # Filtered test runs
    run_filters: list[Any] = [TestRun.project_id.in_(project_ids)]
    if suite_id is not None:
        run_filters.append(TestRun.suite_id == suite_id)
    if start_dt is not None:
        run_filters.append(TestRun.created_at >= start_dt)
    if end_dt is not None:
        run_filters.append(TestRun.created_at < end_dt)
    runs_all = (
        await session.execute(select(TestRun.id, TestRun.project_id).where(*run_filters))
    ).all()
    total_runs = len(runs_all)
    run_count_by_project: dict[uuid.UUID, int] = defaultdict(int)
    for _, pid in runs_all:
        run_count_by_project[pid] += 1

    # Filtered test results (joined with TestRun & outer-joined TestCase/TestSuite)
    res_filters: list[Any] = [TestRun.project_id.in_(project_ids)]
    if suite_id is not None:
        res_filters.append(or_(TestRun.suite_id == suite_id, TestCase.suite_id == suite_id))
    if category and category != "all":
        res_filters.append(TestCase.category == category)
    if status_filter and status_filter != "all":
        res_filters.append(TestResult.status == status_filter)
    if start_dt is not None:
        res_filters.append(TestResult.executed_at >= start_dt)
    if end_dt is not None:
        res_filters.append(TestResult.executed_at < end_dt)

    res_stmt = (
        select(
            TestResult.id,
            TestResult.test_run_id,
            TestResult.test_case_id,
            TestResult.status,
            TestResult.duration_ms,
            TestResult.executed_at,
            TestResult.error_message,
            TestRun.project_id,
            TestRun.name,
            TestCase.code,
            TestCase.title,
            TestCase.category,
            TestSuite.name,
            TestResult.actual_output["browser"].as_string(),
        )
        .join(TestRun, TestResult.test_run_id == TestRun.id)
        .outerjoin(TestCase, TestResult.test_case_id == TestCase.id)
        .outerjoin(TestSuite, TestCase.suite_id == TestSuite.id)
        .where(*res_filters)
        .order_by(TestResult.executed_at.desc())
    )
    res_rows = (await session.execute(res_stmt)).all()

    passed = failed = errors = skipped = 0
    total_dur = 0
    executed_case_ids: set[uuid.UUID] = set()
    by_day: dict[str, dict[str, int]] = defaultdict(
        lambda: {"passed": 0, "failed": 0, "skipped": 0, "error": 0, "dur": 0, "total": 0}
    )
    by_project: dict[uuid.UUID, dict[str, int]] = defaultdict(
        lambda: {"passed": 0, "failed": 0, "skipped": 0, "error": 0, "dur": 0, "total": 0}
    )

    for row in res_rows:
        st = row[3]
        dur = int(row[4] or 0)
        ex_at: datetime = row[5]
        row_pid: uuid.UUID = row[7]
        tc_id: uuid.UUID | None = row[2]
        if tc_id is not None:
            executed_case_ids.add(tc_id)

        total_dur += dur
        day_key = ex_at.strftime("%Y-%m-%d")
        d_bucket = by_day[day_key]
        p_bucket = by_project[row_pid]
        d_bucket["total"] += 1
        d_bucket["dur"] += dur
        p_bucket["total"] += 1
        p_bucket["dur"] += dur

        if st == "passed":
            passed += 1
            d_bucket["passed"] += 1
            p_bucket["passed"] += 1
        elif st == "failed":
            failed += 1
            d_bucket["failed"] += 1
            p_bucket["failed"] += 1
        elif st in {"error", "blocked"}:
            errors += 1
            d_bucket["error"] += 1
            p_bucket["error"] += 1
        elif st == "skipped":
            skipped += 1
            d_bucket["skipped"] += 1
            p_bucket["skipped"] += 1

    total_execs = len(res_rows)
    executed_non_skipped = passed + failed + errors
    pass_pct = round((passed / executed_non_skipped) * 100.0, 1) if executed_non_skipped else None
    avg_dur = round(total_dur / total_execs, 1) if total_execs else 0.0

    # Defects summary (real DB rows!)
    defect_filters: list[Any] = [Defect.project_id.in_(project_ids)]
    if start_dt is not None:
        defect_filters.append(Defect.created_at >= start_dt)
    if end_dt is not None:
        defect_filters.append(Defect.created_at < end_dt)

    defect_rows = (
        await session.execute(
            select(Defect.project_id, Defect.severity, Defect.status).where(*defect_filters)
        )
    ).all()
    open_defects = sum(1 for _, _, dst in defect_rows if dst in OPEN_DEFECT_STATUSES)
    sev_counts: dict[str, int] = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    open_defects_by_proj: dict[uuid.UUID, int] = defaultdict(int)
    for dpid, sev, dst in defect_rows:
        if sev in sev_counts:
            sev_counts[sev] += 1
        if dst in OPEN_DEFECT_STATUSES:
            open_defects_by_proj[dpid] += 1

    # Daily trends (chronological)
    trends: list[DailyExecutionTrendPoint] = []
    for day_key in sorted(by_day.keys()):
        b = by_day[day_key]
        denom = b["passed"] + b["failed"] + b["error"]
        trends.append(
            DailyExecutionTrendPoint(
                date=day_key,
                passed=b["passed"],
                failed=b["failed"],
                skipped=b["skipped"],
                error=b["error"],
                total=b["total"],
                pass_rate=round((b["passed"] / denom) * 100.0, 1) if denom else None,
                avg_duration_ms=round(b["dur"] / b["total"], 1) if b["total"] else 0.0,
            )
        )

    # Project quality trends
    proj_trends: list[ProjectQualityTrendPoint] = []
    for proj in projects:
        pb = by_project[proj.id]
        p_denom = pb["passed"] + pb["failed"] + pb["error"]
        proj_trends.append(
            ProjectQualityTrendPoint(
                project_id=proj.id,
                project_key=proj.key,
                project_name=proj.name,
                total_cases=tc_count_by_project[proj.id],
                total_runs=run_count_by_project[proj.id],
                passed_tests=pb["passed"],
                failed_tests=pb["failed"] + pb["error"],
                skipped_tests=pb["skipped"],
                pass_rate=round((pb["passed"] / p_denom) * 100.0, 1) if p_denom else None,
                open_defects=open_defects_by_proj[proj.id],
                avg_duration_ms=round(pb["dur"] / pb["total"], 1) if pb["total"] else 0.0,
            )
        )

    exec_cov = round((len(executed_case_ids) / total_cases) * 100.0, 1) if total_cases else None
    auto_cov = round((automated_cases / total_cases) * 100.0, 1) if total_cases else None

    from app.services.requirement_service import compute_portfolio_rtm_summary

    rtm_summary = await compute_portfolio_rtm_summary(session, project_ids)
    rtm_available = rtm_summary.total_requirements > 0
    rtm_note = (
        f"Active denominator: {rtm_summary.total_requirements} requirement(s) "
        f"(excl. {rtm_summary.deprecated_count} deprecated). Verified requires ALL linked "
        "tests' latest result = passed and 0 unresolved defects."
        if rtm_available
        else "No active requirements defined yet for this scope; add requirements in /requirements."
    )

    recent = [
        {
            "id": str(r[0]),
            "test_run_id": str(r[1]),
            "run_name": r[8],
            "test_case_code": r[9] or "—",
            "test_case_title": r[10] or "Unnamed test case",
            "category": r[11] or "—",
            "suite_name": r[12] or "Unassigned",
            "status": r[3],
            "browser": r[13],
            "duration_ms": int(r[4] or 0),
            "executed_at": r[5].isoformat(),
            "error_message": r[6],
        }
        for r in res_rows[:25]
    ]

    return AnalyticsSummaryRead(
        generated_at=now,
        total_projects=len(projects),
        total_test_cases=total_cases,
        total_test_runs=total_runs,
        total_test_executions=total_execs,
        passed_tests=passed,
        failed_tests=failed,
        error_tests=errors,
        skipped_tests=skipped,
        test_pass_percentage=pass_pct,
        open_defects=open_defects,
        defects_by_severity=[
            DefectsBySeverityItem(severity=s, count=sev_counts[s])
            for s in ("critical", "high", "medium", "low")
        ],
        average_execution_duration_ms=avg_dur,
        browser_comparison=browser_metrics((r[13], r[3], r[4]) for r in res_rows),
        execution_trends=trends,
        project_quality_trends=proj_trends,
        requirements_coverage=RequirementsCoverageInfo(
            available=rtm_available,
            percentage=rtm_summary.verification_coverage_pct,
            note=rtm_note,
            execution_coverage_pct=exec_cov,
            automation_coverage_pct=auto_cov,
            total_requirements=rtm_summary.total_requirements,
            deprecated_requirements=rtm_summary.deprecated_count,
            with_linked_tests_count=rtm_summary.with_linked_tests_count,
            executed_requirements_count=rtm_summary.executed_requirements_count,
            verified_requirements_count=rtm_summary.verified_requirements_count,
            untested_requirements_count=rtm_summary.untested_requirements_count,
            failing_requirements_count=rtm_summary.failing_requirements_count,
            unresolved_defect_requirements_count=rtm_summary.unresolved_defect_requirements_count,
            req_test_design_coverage_pct=rtm_summary.test_design_coverage_pct,
            req_execution_coverage_pct=rtm_summary.execution_coverage_pct,
            req_verification_coverage_pct=rtm_summary.verification_coverage_pct,
        ),
        recent_results=recent,
        metric_definitions=list(METRIC_DEFINITIONS),
    )


async def next_report_code(session: AsyncSession, project_key: str) -> str:
    prefix = f"{project_key.upper()}-RPT-"
    existing = list(
        (
            await session.execute(
                select(func.count()).select_from(select(TestRun.id).limit(0).subquery())
            )
        )
        .scalars()
        .all()
    )
    del existing
    from app.models.report import Report

    codes = list(
        (await session.execute(select(Report.code).where(Report.code.like(f"{prefix}%")))).scalars()
    )
    max_num = 0
    for code in codes:
        suffix = code[len(prefix) :]
        if suffix.isdigit():
            max_num = max(max_num, int(suffix))
    return f"{prefix}{max_num + 1:03d}"
