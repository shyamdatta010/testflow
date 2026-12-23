"""Manual Test Execution service with deterministic status rules and mixed-suite sync."""

from __future__ import annotations

import contextlib
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.models.defect import Defect, DefectAttachment
from app.models.enums import ManualSessionStatus, ManualStepStatus
from app.models.execution import Artifact, TestResult, TestRun
from app.models.manual_execution import (
    ManualEvidenceAttachment,
    ManualExecutionSession,
    ManualStepResult,
)
from app.models.testing import TestCase
from app.models.user import User
from app.repositories.defect_repo import DefectRepository
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.manual_execution import (
    ManualDefectFromStepRequest,
    ManualEvidenceRead,
    ManualSessionCompleteRequest,
    ManualSessionCreateRequest,
    ManualSessionDetailRead,
    ManualSessionSummaryRead,
    ManualStepResultRead,
    ManualStepUpdateRequest,
)
from app.services.defect_service import MAX_ATTACHMENT_BYTES, _detect_image_suffix
from app.services.project_service import ProjectService

FINAL_RESULT_RULE = (
    "1) Any step 'failed' => 'failed'. "
    "2) Else any step 'blocked' => 'blocked'. "
    "3) Else >= 1 step 'passed' and 0 'pending' => 'passed'. "
    "4) Else => 'skipped'."
)


def calculate_manual_final_result(statuses: list[str]) -> str:
    """Deterministically calculate overall manual execution outcome from step statuses."""
    if any(s == "failed" for s in statuses):
        return "failed"
    if any(s == "blocked" for s in statuses):
        return "blocked"
    if statuses and all(s != "pending" for s in statuses) and any(s == "passed" for s in statuses):
        return "passed"
    return "skipped"


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def compute_active_duration_ms(sess: ManualExecutionSession, now: datetime | None = None) -> int:
    """Return total active execution duration in ms (excludes paused idle time)."""
    total = int(sess.accumulated_duration_ms or 0)
    if sess.status == ManualSessionStatus.IN_PROGRESS.value:
        anchor = _ensure_utc(sess.resumed_at or sess.started_at)
        ref = _ensure_utc(now or datetime.now(UTC))
        if anchor is not None and ref is not None and ref > anchor:
            total += int((ref - anchor).total_seconds() * 1000)
    return max(0, total)


def _format_step_expected(action: str, expected_value: str, input_value: str) -> str:
    if expected_value.strip():
        return expected_value.strip()
    if action == "goto" and input_value.strip():
        return f"Page navigates to {input_value.strip()}."
    if action == "manual_verify":
        return "Verify expected test case behavior."
    return f"Complete step '{action}' as described."


async def recalculate_parent_run(session: AsyncSession, run_id: uuid.UUID) -> None:
    """Synchronize aggregate counts and honest status of a TestRun after manual completion."""
    run = await session.get(TestRun, run_id)
    if run is None:
        return
    rows = list(
        (await session.execute(select(TestResult).where(TestResult.test_run_id == run.id)))
        .scalars()
        .all()
    )
    if not rows:
        return
    passed = failed = skipped = errors = blocked = manual_pending = total_dur = 0
    for r in rows:
        total_dur += int(r.duration_ms or 0)
        out = r.actual_output if isinstance(r.actual_output, dict) else {}
        if r.status == "passed":
            passed += 1
        elif r.status == "failed":
            failed += 1
        elif r.status == "error":
            errors += 1
        elif r.status == "blocked":
            blocked += 1
        elif r.status == "skipped":
            skipped += 1
            if out.get("manual_pending") is True:
                manual_pending += 1

    run.total_count = len(rows)
    run.passed_count = passed
    run.failed_count = failed + errors + blocked
    run.skipped_count = skipped
    run.duration_ms = total_dur
    if run.status != "cancelled":
        if failed > 0 or errors > 0 or blocked > 0:
            run.status = "failed"
        elif manual_pending > 0:
            run.status = "pending_manual"
        else:
            run.status = "completed"
        run.finished_at = datetime.now(UTC)


class ManualExecutionService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._projects = ProjectService(session)
        self._logs = ActivityLogRepository(session)
        self._defects = DefectRepository(session)

    async def _load_session_authorized(
        self, *, user: User, session_id: uuid.UUID, require_write: bool = False
    ) -> ManualExecutionSession:
        stmt = (
            select(ManualExecutionSession)
            .where(ManualExecutionSession.id == session_id)
            .options(
                selectinload(ManualExecutionSession.step_results),
                selectinload(ManualExecutionSession.evidence_attachments),
            )
        )
        sess = (await self._session.execute(stmt)).scalar_one_or_none()
        if sess is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Manual execution session not found.",
            )
        if require_write:
            await self._projects.ensure_project_write_access(user=user, project_id=sess.project_id)
        else:
            await self._projects.get_project_authorized(user=user, project_id=sess.project_id)
        return sess

    async def _to_detail(self, sess: ManualExecutionSession) -> ManualSessionDetailRead:
        tc = await self._session.get(TestCase, sess.test_case_id)
        tester = await self._session.get(User, sess.tester_id)
        statuses = [s.status for s in sess.step_results]
        done_steps = sum(1 for st in statuses if st != "pending")
        return ManualSessionDetailRead(
            id=sess.id,
            project_id=sess.project_id,
            test_case_id=sess.test_case_id,
            test_case_code=tc.code if tc else None,
            test_case_title=tc.title if tc else None,
            test_run_id=sess.test_run_id,
            test_result_id=sess.test_result_id,
            retest_of_session_id=sess.retest_of_session_id,
            tester_id=sess.tester_id,
            tester_name=tester.full_name if tester else None,
            status=ManualSessionStatus(sess.status),
            final_result=sess.final_result,
            computed_duration_ms=compute_active_duration_ms(sess),
            step_count=len(sess.step_results),
            completed_step_count=done_steps,
            started_at=sess.started_at,
            paused_at=sess.paused_at,
            completed_at=sess.completed_at,
            created_at=sess.created_at,
            preconditions_snapshot=sess.preconditions_snapshot,
            expected_result_snapshot=sess.expected_result_snapshot,
            notes=sess.notes,
            accumulated_duration_ms=sess.accumulated_duration_ms,
            resumed_at=sess.resumed_at,
            computed_final_result=calculate_manual_final_result(statuses),
            step_results=[ManualStepResultRead.model_validate(s) for s in sess.step_results],
            evidence_attachments=[
                ManualEvidenceRead.model_validate(e) for e in sess.evidence_attachments
            ],
            final_result_rule=FINAL_RESULT_RULE,
        )

    async def start_session(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        payload: ManualSessionCreateRequest,
    ) -> ManualSessionDetailRead:
        await self._projects.ensure_project_write_access(user=user, project_id=project_id)
        stmt = (
            select(TestCase)
            .where(TestCase.id == payload.test_case_id, TestCase.project_id == project_id)
            .options(selectinload(TestCase.steps))
        )
        tc = (await self._session.execute(stmt)).scalar_one_or_none()
        if tc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Test case not found in this project.",
            )

        if payload.test_run_id is not None:
            run = await self._session.get(TestRun, payload.test_run_id)
            if run is None or run.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Linked test run does not belong to this project.",
                )

        if payload.test_result_id is not None:
            res = await self._session.get(TestResult, payload.test_result_id)
            if res is None or (payload.test_run_id and res.test_run_id != payload.test_run_id):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Linked test result is invalid for this run.",
                )

        if payload.retest_of_session_id is not None:
            prev = await self._session.get(ManualExecutionSession, payload.retest_of_session_id)
            if prev is None or prev.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Retest source session not found in this project.",
                )

        now = datetime.now(UTC)
        sess = ManualExecutionSession(
            project_id=project_id,
            test_case_id=tc.id,
            test_run_id=payload.test_run_id,
            test_result_id=payload.test_result_id,
            retest_of_session_id=payload.retest_of_session_id,
            tester_id=user.id,
            status=ManualSessionStatus.IN_PROGRESS.value,
            preconditions_snapshot=tc.preconditions,
            expected_result_snapshot=tc.expected_result,
            notes=payload.notes.strip(),
            started_at=now,
            resumed_at=now,
        )
        self._session.add(sess)
        await self._session.flush()

        ordered_steps = sorted(tc.steps, key=lambda s: s.step_order)
        if ordered_steps:
            for st in ordered_steps:
                self._session.add(
                    ManualStepResult(
                        session_id=sess.id,
                        test_step_id=st.id,
                        step_order=st.step_order,
                        action=st.action,
                        selector=st.selector,
                        input_value=st.input_value,
                        expected_result=_format_step_expected(
                            st.action, st.expected_value, st.input_value
                        ),
                        status=ManualStepStatus.PENDING.value,
                    )
                )
        else:
            self._session.add(
                ManualStepResult(
                    session_id=sess.id,
                    test_step_id=None,
                    step_order=1,
                    action="manual_verify",
                    expected_result=tc.expected_result or "Verify expected test case behavior.",
                    status=ManualStepStatus.PENDING.value,
                )
            )

        await self._logs.record(
            user_id=user.id,
            action="manual_session.started",
            entity_type="manual_session",
            entity_id=sess.id,
            metadata={"test_case_code": tc.code, "project_id": str(project_id)},
        )
        await self._session.commit()
        loaded = await self._load_session_authorized(user=user, session_id=sess.id)
        return await self._to_detail(loaded)

    async def list_sessions(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        test_case_id: uuid.UUID | None = None,
        status_filter: str | None = None,
        final_result: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ManualSessionSummaryRead], int]:
        await self._projects.get_project_authorized(user=user, project_id=project_id)
        filters: list[Any] = [ManualExecutionSession.project_id == project_id]
        if test_case_id is not None:
            filters.append(ManualExecutionSession.test_case_id == test_case_id)
        if status_filter and status_filter != "all":
            filters.append(ManualExecutionSession.status == status_filter)
        if final_result and final_result != "all":
            filters.append(ManualExecutionSession.final_result == final_result)

        total = int(
            (
                await self._session.execute(
                    select(func.count(ManualExecutionSession.id)).where(*filters)
                )
            ).scalar_one()
        )
        stmt = (
            select(ManualExecutionSession, TestCase.code, TestCase.title, User.full_name)
            .outerjoin(TestCase, ManualExecutionSession.test_case_id == TestCase.id)
            .outerjoin(User, ManualExecutionSession.tester_id == User.id)
            .where(*filters)
            .options(selectinload(ManualExecutionSession.step_results))
            .order_by(ManualExecutionSession.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(stmt)).all()
        items = [
            ManualSessionSummaryRead(
                id=sess.id,
                project_id=sess.project_id,
                test_case_id=sess.test_case_id,
                test_case_code=code,
                test_case_title=title,
                test_run_id=sess.test_run_id,
                test_result_id=sess.test_result_id,
                retest_of_session_id=sess.retest_of_session_id,
                tester_id=sess.tester_id,
                tester_name=tname,
                status=ManualSessionStatus(sess.status),
                final_result=sess.final_result,
                computed_duration_ms=compute_active_duration_ms(sess),
                step_count=len(sess.step_results),
                completed_step_count=sum(1 for s in sess.step_results if s.status != "pending"),
                started_at=sess.started_at,
                paused_at=sess.paused_at,
                completed_at=sess.completed_at,
                created_at=sess.created_at,
            )
            for sess, code, title, tname in rows
        ]
        return items, total

    async def get_session(self, *, user: User, session_id: uuid.UUID) -> ManualSessionDetailRead:
        sess = await self._load_session_authorized(
            user=user, session_id=session_id, require_write=False
        )
        return await self._to_detail(sess)

    async def update_step(
        self,
        *,
        user: User,
        session_id: uuid.UUID,
        step_id: uuid.UUID,
        payload: ManualStepUpdateRequest,
    ) -> ManualSessionDetailRead:
        sess = await self._load_session_authorized(
            user=user, session_id=session_id, require_write=True
        )
        if sess.status not in {
            ManualSessionStatus.IN_PROGRESS.value,
            ManualSessionStatus.PAUSED.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot modify steps of a completed or cancelled session.",
            )
        step = next((s for s in sess.step_results if s.id == step_id), None)
        if step is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Manual step not found."
            )
        if payload.actual_result is not None:
            step.actual_result = payload.actual_result.strip()
        if payload.notes is not None:
            step.notes = payload.notes.strip()
        if payload.status is not None:
            step.status = payload.status.value
            step.executed_at = (
                None if payload.status == ManualStepStatus.PENDING else datetime.now(UTC)
            )
        await self._session.commit()
        return await self._to_detail(sess)

    async def update_notes(
        self, *, user: User, session_id: uuid.UUID, notes: str
    ) -> ManualSessionDetailRead:
        sess = await self._load_session_authorized(
            user=user, session_id=session_id, require_write=True
        )
        sess.notes = notes.strip()
        await self._session.commit()
        return await self._to_detail(sess)

    async def pause_session(self, *, user: User, session_id: uuid.UUID) -> ManualSessionDetailRead:
        sess = await self._load_session_authorized(
            user=user, session_id=session_id, require_write=True
        )
        if sess.status != ManualSessionStatus.IN_PROGRESS.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only an in-progress session can be paused.",
            )
        now = datetime.now(UTC)
        sess.accumulated_duration_ms = compute_active_duration_ms(sess, now=now)
        sess.status = ManualSessionStatus.PAUSED.value
        sess.paused_at = now
        sess.resumed_at = None
        await self._logs.record(
            user_id=user.id,
            action="manual_session.paused",
            entity_type="manual_session",
            entity_id=sess.id,
        )
        await self._session.commit()
        return await self._to_detail(sess)

    async def resume_session(self, *, user: User, session_id: uuid.UUID) -> ManualSessionDetailRead:
        sess = await self._load_session_authorized(
            user=user, session_id=session_id, require_write=True
        )
        if sess.status != ManualSessionStatus.PAUSED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only a paused session can be resumed.",
            )
        sess.status = ManualSessionStatus.IN_PROGRESS.value
        sess.resumed_at = datetime.now(UTC)
        sess.paused_at = None
        await self._logs.record(
            user_id=user.id,
            action="manual_session.resumed",
            entity_type="manual_session",
            entity_id=sess.id,
        )
        await self._session.commit()
        return await self._to_detail(sess)

    async def cancel_session(self, *, user: User, session_id: uuid.UUID) -> ManualSessionDetailRead:
        sess = await self._load_session_authorized(
            user=user, session_id=session_id, require_write=True
        )
        if sess.status not in {
            ManualSessionStatus.IN_PROGRESS.value,
            ManualSessionStatus.PAUSED.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Session is already closed.",
            )
        now = datetime.now(UTC)
        sess.accumulated_duration_ms = compute_active_duration_ms(sess, now=now)
        sess.status = ManualSessionStatus.CANCELLED.value
        sess.completed_at = now
        await self._logs.record(
            user_id=user.id,
            action="manual_session.cancelled",
            entity_type="manual_session",
            entity_id=sess.id,
        )
        await self._session.commit()
        return await self._to_detail(sess)

    async def complete_session(
        self,
        *,
        user: User,
        session_id: uuid.UUID,
        payload: ManualSessionCompleteRequest,
    ) -> ManualSessionDetailRead:
        sess = await self._load_session_authorized(
            user=user, session_id=session_id, require_write=True
        )
        if sess.status not in {
            ManualSessionStatus.IN_PROGRESS.value,
            ManualSessionStatus.PAUSED.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Session has already been completed or cancelled.",
            )

        now = datetime.now(UTC)
        if payload.notes is not None:
            sess.notes = payload.notes.strip()

        pending = [s for s in sess.step_results if s.status == "pending"]
        if pending:
            if not payload.skip_pending:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"{len(pending)} step(s) are still pending. "
                        "Record each step outcome or enable 'Skip remaining pending steps'."
                    ),
                )
            for s in pending:
                s.status = ManualStepStatus.SKIPPED.value
                s.executed_at = now

        duration_ms = compute_active_duration_ms(sess, now=now)
        statuses = [s.status for s in sess.step_results]
        final_result = calculate_manual_final_result(statuses)

        sess.accumulated_duration_ms = duration_ms
        sess.status = ManualSessionStatus.COMPLETED.value
        sess.final_result = final_result
        sess.completed_at = now
        sess.resumed_at = None
        sess.paused_at = None

        tc = await self._session.get(TestCase, sess.test_case_id)
        proj = await self._projects.get_project_authorized(user=user, project_id=sess.project_id)

        # Create or link a persisted TestRun so Dashboard, Analytics, Reports & RTM include it!
        run_id = sess.test_run_id
        if run_id is None:
            manual_run = TestRun(
                project_id=sess.project_id,
                suite_id=tc.suite_id if tc else None,
                name=f"Manual Execution — {tc.code if tc else 'Case'}",
                trigger_type="manual_session",
                environment_url=proj.base_url,
                status="failed" if final_result in {"failed", "blocked"} else "completed",
                total_count=1,
                passed_count=1 if final_result == "passed" else 0,
                failed_count=1 if final_result in {"failed", "blocked"} else 0,
                skipped_count=1 if final_result == "skipped" else 0,
                duration_ms=duration_ms,
                started_at=sess.started_at,
                finished_at=now,
                triggered_by=user.id,
            )
            self._session.add(manual_run)
            await self._session.flush()
            run_id = manual_run.id
            sess.test_run_id = run_id

        error_msg: str | None = None
        failed_steps = [s for s in sess.step_results if s.status in {"failed", "blocked"}]
        if failed_steps:
            first_f = failed_steps[0]
            error_msg = (
                f"Step #{first_f.step_order} {first_f.status}: "
                f"{first_f.actual_result or first_f.notes or 'Manual verification failed.'}"
            )

        actual_payload: dict[str, Any] = {
            "expected": sess.expected_result_snapshot or "Manual verification",
            "actual": f"Manual session completed as '{final_result}' by {user.full_name}.",
            "manual_session_id": str(sess.id),
            "manual_pending": False,
            "tester_name": user.full_name,
            "notes": sess.notes,
            "steps": [
                {
                    "step": s.step_order,
                    "action": s.action,
                    "expected": s.expected_result,
                    "actual": s.actual_result or s.status,
                    "status": s.status,
                    "notes": s.notes,
                }
                for s in sess.step_results
            ],
        }

        result_row: TestResult | None = None
        if sess.test_result_id is not None:
            result_row = await self._session.get(TestResult, sess.test_result_id)
        if result_row is not None:
            result_row.status = final_result
            result_row.duration_ms = duration_ms
            result_row.error_message = error_msg
            result_row.actual_output = actual_payload
            result_row.executed_at = now
        else:
            result_row = TestResult(
                test_run_id=run_id,
                test_case_id=sess.test_case_id,
                status=final_result,
                duration_ms=duration_ms,
                error_message=error_msg,
                actual_output=actual_payload,
                executed_at=now,
            )
            self._session.add(result_row)
            await self._session.flush()
            sess.test_result_id = result_row.id

        # Link copied evidence artifacts to TestResult so run inspection displays them too
        storage_root = Path(self._settings.artifact_storage_dir).resolve()
        for ev in sess.evidence_attachments:
            src = (storage_root / ev.storage_path).resolve()
            if src.is_relative_to(storage_root) and src.exists():
                suffix = Path(ev.storage_path).suffix or ".png"
                copy_name = f"{uuid.uuid4().hex}{suffix}"
                dest = (storage_root / copy_name).resolve()
                if dest.is_relative_to(storage_root):
                    shutil.copy2(src, dest)
                    self._session.add(
                        Artifact(
                            test_result_id=result_row.id,
                            type="screenshot",
                            storage_path=copy_name,
                            mime_type=ev.mime_type,
                            size_bytes=ev.size_bytes,
                        )
                    )

        await self._session.flush()
        await recalculate_parent_run(self._session, run_id)

        await self._logs.record(
            user_id=user.id,
            action="manual_session.completed",
            entity_type="manual_session",
            entity_id=sess.id,
            metadata={"final_result": final_result, "duration_ms": duration_ms},
        )
        await self._session.commit()
        return await self._to_detail(sess)

    async def retest_session(self, *, user: User, session_id: uuid.UUID) -> ManualSessionDetailRead:
        orig = await self._load_session_authorized(
            user=user, session_id=session_id, require_write=True
        )
        return await self.start_session(
            user=user,
            project_id=orig.project_id,
            payload=ManualSessionCreateRequest(
                test_case_id=orig.test_case_id,
                retest_of_session_id=orig.id,
                notes=f"Retest of manual session {str(orig.id)[:8]}.",
            ),
        )

    async def upload_evidence(
        self,
        *,
        user: User,
        session_id: uuid.UUID,
        step_result_id: uuid.UUID | None,
        filename: str,
        mime_type: str,
        content: bytes,
    ) -> ManualEvidenceRead:
        sess = await self._load_session_authorized(
            user=user, session_id=session_id, require_write=True
        )
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Evidence file is empty."
            )
        if len(content) > MAX_ATTACHMENT_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Evidence attachment exceeds 5 MiB limit.",
            )
        suffix = _detect_image_suffix(mime_type, content)
        if step_result_id is not None and not any(
            s.id == step_result_id for s in sess.step_results
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Step does not belong to this manual session.",
            )

        storage_root = Path(self._settings.artifact_storage_dir).resolve()
        storage_root.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex}{suffix}"
        dest = (storage_root / stored_name).resolve()
        if not dest.is_relative_to(storage_root):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsafe path.")
        dest.write_bytes(content)

        safe_orig = Path(filename or f"evidence{suffix}").name[:180]
        record = ManualEvidenceAttachment(
            session_id=sess.id,
            step_result_id=step_result_id,
            uploaded_by=user.id,
            original_filename=safe_orig,
            storage_path=stored_name,
            mime_type=mime_type.split(";", 1)[0].strip().lower(),
            size_bytes=len(content),
        )
        self._session.add(record)
        await self._logs.record(
            user_id=user.id,
            action="manual_session.evidence_uploaded",
            entity_type="manual_session",
            entity_id=sess.id,
            metadata={"filename": safe_orig, "size_bytes": len(content)},
        )
        await self._session.commit()
        await self._session.refresh(record)
        return ManualEvidenceRead.model_validate(record)

    async def get_evidence_file(
        self, *, user: User, evidence_id: uuid.UUID
    ) -> tuple[Path, ManualEvidenceAttachment]:
        ev = await self._session.get(ManualEvidenceAttachment, evidence_id)
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Evidence attachment not found."
            )
        sess = await self._session.get(ManualExecutionSession, ev.session_id)
        if sess is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Manual session not found."
            )
        await self._projects.get_project_authorized(user=user, project_id=sess.project_id)
        storage_root = Path(self._settings.artifact_storage_dir).resolve()
        file_path = (storage_root / ev.storage_path).resolve()
        if not file_path.is_relative_to(storage_root) or not file_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Evidence file missing."
            )
        return file_path, ev

    async def delete_evidence(self, *, user: User, evidence_id: uuid.UUID) -> None:
        ev = await self._session.get(ManualEvidenceAttachment, evidence_id)
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Evidence attachment not found."
            )
        sess = await self._session.get(ManualExecutionSession, ev.session_id)
        if sess is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=sess.project_id)
        storage_root = Path(self._settings.artifact_storage_dir).resolve()
        target = (storage_root / ev.storage_path).resolve()
        await self._session.delete(ev)
        await self._session.commit()
        if target.is_relative_to(storage_root):
            with contextlib.suppress(OSError):
                target.unlink(missing_ok=True)

    async def create_defect_from_step(
        self,
        *,
        user: User,
        session_id: uuid.UUID,
        step_id: uuid.UUID,
        payload: ManualDefectFromStepRequest,
    ) -> dict[str, Any]:
        sess = await self._load_session_authorized(
            user=user, session_id=session_id, require_write=True
        )
        step = next((s for s in sess.step_results if s.id == step_id), None)
        if step is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Step not found.")
        if step.status not in {"failed", "blocked"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Defects can only be created from 'failed' or 'blocked' manual steps.",
            )

        proj = await self._projects.get_project_authorized(user=user, project_id=sess.project_id)
        tc = await self._session.get(TestCase, sess.test_case_id)
        code = await self._defects.next_code(project_id=proj.id, project_key=proj.key)

        repro_lines = [
            f"{s.step_order}. {s.action} — Expected: {s.expected_result}"
            + (f" (Actual: {s.actual_result})" if s.actual_result else "")
            for s in sess.step_results
            if s.step_order <= step.step_order
        ]
        prefix = tc.code if tc else "MANUAL"
        defect_title = (
            payload.title.strip()
            if payload.title and payload.title.strip()
            else f"{prefix} Step #{step.step_order} {step.status}: {step.action}"
        )[:200]

        desc = f"Filed from manual execution session {str(sess.id)[:8]}. {step.notes}".strip()
        defect = Defect(
            project_id=proj.id,
            code=code,
            title=defect_title,
            description=desc,
            steps_to_reproduce="\n".join(repro_lines),
            expected_behavior=step.expected_result,
            actual_behavior=step.actual_result or f"Marked '{step.status}' by {user.full_name}.",
            severity=payload.severity.value,
            priority=payload.priority.value,
            status="new",
            test_case_id=sess.test_case_id,
            test_run_id=sess.test_run_id,
            test_result_id=sess.test_result_id,
            reported_by=user.id,
        )
        self._session.add(defect)
        await self._session.flush()

        copied = 0
        if payload.attach_step_evidence:
            storage_root = Path(self._settings.artifact_storage_dir).resolve()
            for ev in sess.evidence_attachments:
                if ev.step_result_id not in {None, step.id}:
                    continue
                src = (storage_root / ev.storage_path).resolve()
                if src.is_relative_to(storage_root) and src.exists():
                    suffix = Path(ev.storage_path).suffix or ".png"
                    copy_name = f"{uuid.uuid4().hex}{suffix}"
                    dest = (storage_root / copy_name).resolve()
                    if dest.is_relative_to(storage_root):
                        shutil.copy2(src, dest)
                        self._session.add(
                            DefectAttachment(
                                defect_id=defect.id,
                                uploaded_by=user.id,
                                original_filename=ev.original_filename,
                                storage_path=copy_name,
                                mime_type=ev.mime_type,
                                size_bytes=ev.size_bytes,
                            )
                        )
                        copied += 1

        await self._logs.record(
            user_id=user.id,
            action="defect.created_from_manual_step",
            entity_type="defect",
            entity_id=defect.id,
            metadata={"code": code, "session_id": str(sess.id), "step_order": step.step_order},
        )
        await self._session.commit()
        return {"id": str(defect.id), "code": defect.code, "copied_attachments": copied}
