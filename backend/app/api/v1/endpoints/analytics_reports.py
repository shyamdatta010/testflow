"""Analytics, PDF/CSV Reports, and Activity Log REST endpoints (live DB records only)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db_session, get_project_service
from app.models.defect import Defect
from app.models.enums import UserRole
from app.models.execution import TestResult, TestRun
from app.models.project import Project
from app.models.report import ActivityLog, Report
from app.models.testing import TestCase
from app.models.user import User
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.analytics import (
    ActivityLogRead,
    AnalyticsSummaryRead,
    ReportGenerateRequest,
    ReportRead,
)
from app.services.analytics_service import (
    browser_metrics,
    build_analytics_summary,
    get_accessible_projects,
    next_report_code,
)
from app.services.project_service import ProjectService
from app.services.report_exporter import export_report_csv, export_report_pdf

router = APIRouter(tags=["Analytics & Reports"])


@router.get("/analytics/summary", response_model=AnalyticsSummaryRead)
async def get_analytics_summary(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_id: Annotated[uuid.UUID | None, Query()] = None,
    suite_id: Annotated[uuid.UUID | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> AnalyticsSummaryRead:
    return await build_analytics_summary(
        session=session,
        user=current_user,
        project_id=project_id,
        suite_id=suite_id,
        category=category,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
    )


async def _build_report_snapshot(
    *,
    session: AsyncSession,
    project: Project,
    user: User,
    report_code: str,
    title: str,
    test_run_id: uuid.UUID | None = None,
    suite_id: uuid.UUID | None = None,
    category: str | None = None,
    status_filter: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict[str, Any]:
    analytics = await build_analytics_summary(
        session=session,
        user=user,
        project_id=project.id,
        suite_id=suite_id,
        category=category,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
    )

    filters: list[Any] = [TestRun.project_id == project.id]
    if test_run_id is not None:
        filters.append(TestResult.test_run_id == test_run_id)
    if suite_id is not None:
        filters.append(or_(TestRun.suite_id == suite_id, TestCase.suite_id == suite_id))
    if category and category != "all":
        filters.append(TestCase.category == category)
    if status_filter and status_filter != "all":
        filters.append(TestResult.status == status_filter)
    if date_from is not None:
        filters.append(TestResult.executed_at >= datetime.combine(date_from, time.min, tzinfo=UTC))
    if date_to is not None:
        filters.append(
            TestResult.executed_at
            < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=UTC)
        )

    stmt = (
        select(
            TestRun.name,
            TestCase.code,
            TestCase.title,
            TestCase.category,
            TestResult.status,
            TestResult.duration_ms,
            TestResult.error_message,
            TestResult.executed_at,
            TestResult.actual_output["browser"].as_string(),
        )
        .join(TestRun, TestResult.test_run_id == TestRun.id)
        .outerjoin(TestCase, TestResult.test_case_id == TestCase.id)
        .where(*filters)
        .order_by(TestResult.executed_at.desc())
        .limit(500)
    )
    res_rows = (await session.execute(stmt)).all()
    detailed = [
        {
            "run_name": r[0],
            "browser": r[8],
            "test_case_code": r[1] or "—",
            "test_case_title": r[2] or "Unnamed test case",
            "category": r[3] or "—",
            "status": r[4],
            "duration_ms": int(r[5] or 0),
            "error_message": r[6] or "",
            "executed_at": r[7].isoformat(),
        }
        for r in res_rows
    ]
    failed = [d for d in detailed if d["status"] in {"failed", "error"}]

    defect_count = int(
        (
            await session.execute(
                select(func.count(Defect.id)).where(Defect.project_id == project.id)
            )
        ).scalar_one()
    )

    return {
        "report_code": report_code,
        "title": title,
        "project_name": project.name,
        "project_key": project.key,
        "base_url": project.base_url,
        "generated_at": datetime.now(UTC).isoformat(),
        "filters": {
            "test_run_id": str(test_run_id) if test_run_id else None,
            "suite_id": str(suite_id) if suite_id else None,
            "category": category,
            "status": status_filter,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
        },
        "summary": {
            "total_test_cases": analytics.total_test_cases,
            "total_test_executions": len(detailed),
            "passed_tests": sum(1 for d in detailed if d["status"] == "passed"),
            "failed_tests": sum(1 for d in detailed if d["status"] == "failed"),
            "error_tests": sum(1 for d in detailed if d["status"] == "error"),
            "skipped_tests": sum(1 for d in detailed if d["status"] == "skipped"),
            "test_pass_percentage": analytics.test_pass_percentage,
            "average_execution_duration_ms": analytics.average_execution_duration_ms,
            "open_defects": analytics.open_defects,
            "total_defects": defect_count,
        },
        "requirements_traceability": analytics.requirements_coverage.model_dump(),
        "defects_by_severity": [i.model_dump() for i in analytics.defects_by_severity],
        "browser_comparison": browser_metrics((r[8], r[4], r[5]) for r in res_rows),
        "results": detailed,
        "failed_results": failed,
    }


@router.post("/reports/generate", response_model=ReportRead, status_code=status.HTTP_201_CREATED)
async def generate_report(
    payload: ReportGenerateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> ReportRead:
    project = await project_service.ensure_project_write_access(
        user=current_user,
        project_id=payload.project_id,
    )
    code = await next_report_code(session, project.key)
    title = (payload.title or f"{project.name} QA Report ({payload.format.upper()})").strip()
    snapshot = await _build_report_snapshot(
        session=session,
        project=project,
        user=current_user,
        report_code=code,
        title=title,
        test_run_id=payload.test_run_id,
        suite_id=payload.suite_id,
        category=payload.category,
        status_filter=payload.status,
        date_from=payload.date_from,
        date_to=payload.date_to,
    )
    s = snapshot["summary"]
    report = Report(
        project_id=project.id,
        test_run_id=payload.test_run_id,
        code=code,
        title=title,
        format=payload.format,
        total_cases=int(s["total_test_executions"]),
        passed_count=int(s["passed_tests"]),
        flaky_count=int(s["skipped_tests"]),
        failed_count=int(s["failed_tests"]) + int(s["error_tests"]),
        summary_payload=snapshot,
        generated_by=current_user.id,
    )
    session.add(report)
    await session.flush()
    await ActivityLogRepository(session).record(
        user_id=current_user.id,
        action="report.generated",
        entity_type="report",
        entity_id=report.id,
        metadata={"code": code, "format": payload.format, "project_id": str(project.id)},
    )
    await session.commit()
    await session.refresh(report)
    return ReportRead(
        **{k: getattr(report, k) for k in ReportRead.model_fields if hasattr(report, k)},
        project_name=project.name,
        generated_by_name=current_user.full_name,
    )


@router.get("/reports", response_model=list[ReportRead])
async def list_reports(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[ReportRead]:
    projects = await get_accessible_projects(session, current_user, project_id=project_id)
    if not projects:
        return []
    proj_map = {p.id: p.name for p in projects}
    stmt = (
        select(Report, User.full_name)
        .outerjoin(User, Report.generated_by == User.id)
        .where(Report.project_id.in_(list(proj_map.keys())))
        .order_by(Report.created_at.desc())
        .limit(100)
    )
    rows = (await session.execute(stmt)).all()
    return [
        ReportRead(
            **{k: getattr(r, k) for k in ReportRead.model_fields if hasattr(r, k)},
            project_name=proj_map.get(r.project_id),
            generated_by_name=uname,
        )
        for r, uname in rows
    ]


@router.get("/reports/{report_id}/download")
async def download_report(
    report_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    format_override: Annotated[str | None, Query(alias="format")] = None,
) -> Response:
    report = await session.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    await project_service.get_project_authorized(user=current_user, project_id=report.project_id)

    fmt = (format_override or report.format).lower()
    if fmt == "pdf":
        data = export_report_pdf(report.summary_payload)
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{report.code}.pdf"'},
        )
    if fmt == "csv":
        data = export_report_csv(report.summary_payload)
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{report.code}.csv"'},
        )
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Supported download formats are 'pdf' and 'csv'.",
    )


@router.get("/activity-logs", response_model=dict[str, Any])
async def list_activity_logs(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    entity_type: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    filters: list[Any] = []
    if current_user.role != UserRole.ADMIN.value:
        filters.append(ActivityLog.user_id == current_user.id)
    if entity_type and entity_type != "all":
        filters.append(ActivityLog.entity_type == entity_type)
    if search:
        term = f"%{search.strip().lower()}%"
        filters.append(
            or_(
                func.lower(ActivityLog.action).like(term),
                func.lower(ActivityLog.entity_type).like(term),
            )
        )

    total = int(
        (await session.execute(select(func.count(ActivityLog.id)).where(*filters))).scalar_one()
    )
    stmt = (
        select(ActivityLog, User.full_name, User.role)
        .outerjoin(User, ActivityLog.user_id == User.id)
        .where(*filters)
        .order_by(ActivityLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await session.execute(stmt)).all()
    items = [
        ActivityLogRead(
            id=log.id,
            user_id=log.user_id,
            actor_name=name,
            actor_role=role,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            metadata_json=log.metadata_json,
            created_at=log.created_at,
        ).model_dump(mode="json")
        for log, name, role in rows
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}
