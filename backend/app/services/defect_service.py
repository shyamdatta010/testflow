"""Domain service for Defect Tracking, lifecycle transitions, attachments & auto-drafting."""

from __future__ import annotations

import contextlib
import shutil
import uuid
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.models.defect import Defect, DefectAttachment
from app.models.enums import DefectPriority, DefectSeverity, DefectStatus
from app.models.execution import TestResult, TestRun
from app.models.project import Project
from app.models.testing import TestCase
from app.models.user import User
from app.repositories.defect_repo import DefectRepository
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.defect import (
    DefectActivityRead,
    DefectAttachmentRead,
    DefectCommentCreateRequest,
    DefectCommentRead,
    DefectCreateRequest,
    DefectDetailRead,
    DefectDraftFromResultRead,
    DefectFromResultConfirmRequest,
    DefectRead,
    DefectTransitionRequest,
    DefectUpdateRequest,
)
from app.services.defect_state_machine import (
    DefectStateMachine,
    InvalidDefectTransitionError,
)
from app.services.project_service import ProjectService

MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024  # 5 MiB cap per screenshot attachment

_IMAGE_SIGNATURES: dict[str, tuple[bytes, str]] = {
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "image/webp": (b"RIFF", ".webp"),
}


def _detect_image_suffix(mime_type: str, content: bytes) -> str:
    clean_mime = mime_type.split(";", 1)[0].strip().lower()
    if clean_mime not in _IMAGE_SIGNATURES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PNG, JPEG, and WebP screenshot attachments are supported.",
        )
    magic, suffix = _IMAGE_SIGNATURES[clean_mime]
    if not content.startswith(magic):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file bytes do not match the declared image content type.",
        )
    if clean_mime == "image/webp" and content[8:12] != b"WEBP":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a valid WebP image.",
        )
    return suffix


def _format_repro_steps(test_case: TestCase | None, result: TestResult) -> str:
    lines: list[str] = []
    if test_case and test_case.steps:
        for st in sorted(test_case.steps, key=lambda s: s.step_order):
            detail = st.selector or ""
            val = st.input_value or st.expected_value or ""
            part = f"{st.step_order}. {st.action}"
            if detail:
                part += f" on {detail}"
            if val:
                part += f" ({val})"
            lines.append(part)
    elif test_case and isinstance(test_case.request_config, dict):
        cfg = test_case.request_config
        target = cfg.get("path") or cfg.get("url", "/")
        lines.append(f"1. Send {cfg.get('method', 'GET')} request to {target}")
        if cfg.get("assertions"):
            lines.append("2. Evaluate configured response assertions.")
    elif result.actual_output and isinstance(result.actual_output.get("steps"), list):
        for idx, st in enumerate(result.actual_output["steps"], start=1):
            if isinstance(st, dict):
                lines.append(f"{idx}. {st.get('action', '')} — {st.get('actual', '')}")
    return "\n".join(lines) or "1. Execute the linked automated test case to reproduce."


class DefectService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._projects = ProjectService(session)
        self._defects = DefectRepository(session)
        self._logs = ActivityLogRepository(session)

    async def list_defects(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        status_filter: str | None,
        severity: str | None,
        priority: str | None,
        assigned_to: uuid.UUID | None,
        unassigned_only: bool,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[DefectRead], int]:
        project = await self._projects.get_project_authorized(user=user, project_id=project_id)
        rows, total = await self._defects.list_by_project(
            project_id=project.id,
            status=status_filter,
            severity=severity,
            priority=priority,
            assigned_to=assigned_to,
            unassigned_only=unassigned_only,
            search=search,
            offset=(page - 1) * page_size,
            limit=page_size,
        )
        enriched = await self._enrich_many(rows, project)
        return enriched, total

    async def create_defect(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        payload: DefectCreateRequest,
    ) -> DefectDetailRead:
        project = await self._projects.ensure_project_write_access(user=user, project_id=project_id)
        await self._validate_links(
            project_id=project.id,
            assigned_to=payload.assigned_to,
            test_case_id=payload.test_case_id,
            test_run_id=payload.test_run_id,
            test_result_id=payload.test_result_id,
        )
        code = await self._defects.next_code(project_id=project.id, project_key=project.key)
        defect = Defect(
            project_id=project.id,
            code=code,
            title=payload.title,
            description=payload.description.strip(),
            steps_to_reproduce=payload.steps_to_reproduce.strip(),
            expected_behavior=payload.expected_behavior.strip(),
            actual_behavior=payload.actual_behavior.strip(),
            severity=payload.severity.value,
            priority=payload.priority.value,
            status=DefectStatus.NEW.value,
            test_case_id=payload.test_case_id,
            test_run_id=payload.test_run_id,
            test_result_id=payload.test_result_id,
            reported_by=user.id,
            assigned_to=payload.assigned_to,
        )
        await self._defects.create(defect)
        await self._logs.record(
            user_id=user.id,
            action="defect.created",
            entity_type="defect",
            entity_id=defect.id,
            metadata={"code": code, "severity": defect.severity, "priority": defect.priority},
        )
        await self._session.commit()
        return await self.get_defect_detail(user=user, defect_id=defect.id)

    async def build_draft_from_result(
        self,
        *,
        user: User,
        result_id: uuid.UUID,
    ) -> DefectDraftFromResultRead:
        result, run, project, case = await self._load_result_context(
            user=user, result_id=result_id, require_write=True
        )
        if result.status not in {"failed", "error"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Defects can only be auto-drafted from failed or errored test results.",
            )

        out = result.actual_output or {}
        case_label = f"{case.code}: {case.title}" if case else "Automated test case"
        expected = str(out.get("expected") or (case.expected_result if case else "") or "")
        actual = str(result.error_message or out.get("actual") or f"Result status: {result.status}")
        screenshots = [a.id for a in result.artifacts if a.type == "screenshot"]
        severity = DefectSeverity.HIGH if result.status == "error" else DefectSeverity.MEDIUM
        priority = DefectPriority.P2 if result.status == "error" else DefectPriority.P3
        if case and case.priority == "critical":
            severity = DefectSeverity.CRITICAL
            priority = DefectPriority.P1

        return DefectDraftFromResultRead(
            project_id=project.id,
            project_name=project.name,
            test_case_id=case.id if case else None,
            test_case_code=case.code if case else None,
            test_case_title=case.title if case else None,
            test_run_id=run.id,
            test_run_name=run.name,
            test_result_id=result.id,
            title=f"[Auto] Failure in {case_label}"[:200],
            description=(
                f"Auto-drafted from failed test execution '{run.name}' "
                f"(duration: {result.duration_ms} ms)."
            ),
            steps_to_reproduce=_format_repro_steps(case, result),
            expected_behavior=expected,
            actual_behavior=actual,
            severity=severity,
            priority=priority,
            screenshot_artifact_ids=screenshots,
        )

    async def create_from_result_confirmed(
        self,
        *,
        user: User,
        result_id: uuid.UUID,
        payload: DefectFromResultConfirmRequest,
    ) -> DefectDetailRead:
        result, run, project, case = await self._load_result_context(
            user=user, result_id=result_id, require_write=True
        )
        if result.status not in {"failed", "error"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Defects can only be generated from failed or errored test results.",
            )
        await self._validate_links(
            project_id=project.id,
            assigned_to=payload.assigned_to,
            test_case_id=case.id if case else None,
            test_run_id=run.id,
            test_result_id=result.id,
        )
        code = await self._defects.next_code(project_id=project.id, project_key=project.key)
        defect = Defect(
            project_id=project.id,
            code=code,
            title=payload.title.strip(),
            description=payload.description.strip(),
            steps_to_reproduce=payload.steps_to_reproduce.strip(),
            expected_behavior=payload.expected_behavior.strip(),
            actual_behavior=payload.actual_behavior.strip(),
            severity=payload.severity.value,
            priority=payload.priority.value,
            status=DefectStatus.NEW.value,
            test_case_id=case.id if case else None,
            test_run_id=run.id,
            test_result_id=result.id,
            reported_by=user.id,
            assigned_to=payload.assigned_to,
        )
        await self._defects.create(defect)

        copied_count = 0
        if payload.attach_failure_screenshots:
            storage_root = Path(self._settings.artifact_storage_dir).resolve()
            dest_root = (storage_root / "defects").resolve()
            dest_root.mkdir(parents=True, exist_ok=True)
            for art in result.artifacts:
                if art.type != "screenshot":
                    continue
                src_path = (storage_root / art.storage_path).resolve()
                if not src_path.is_relative_to(storage_root) or not src_path.exists():
                    continue
                ext = src_path.suffix or ".png"
                rel_name = f"defects/{uuid.uuid4().hex}{ext}"
                dest_path = (storage_root / rel_name).resolve()
                if not dest_path.is_relative_to(storage_root):
                    continue
                shutil.copyfile(src_path, dest_path)
                await self._defects.add_attachment(
                    defect_id=defect.id,
                    uploaded_by=user.id,
                    original_filename=f"{code}-failure-{copied_count + 1}{ext}",
                    storage_path=rel_name,
                    mime_type=art.mime_type or "image/png",
                    size_bytes=dest_path.stat().st_size,
                )
                copied_count += 1

        await self._logs.record(
            user_id=user.id,
            action="defect.created_from_result",
            entity_type="defect",
            entity_id=defect.id,
            metadata={
                "code": code,
                "test_run_id": str(run.id),
                "test_result_id": str(result.id),
                "attachments_copied": copied_count,
            },
        )
        await self._session.commit()
        return await self.get_defect_detail(user=user, defect_id=defect.id)

    async def get_defect_detail(self, *, user: User, defect_id: uuid.UUID) -> DefectDetailRead:
        defect = await self._defects.get_by_id(defect_id)
        if defect is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Defect not found.")
        project = await self._projects.get_project_authorized(
            user=user,
            project_id=defect.project_id,
        )
        base = (await self._enrich_many([defect], project))[0]
        user_ids = {c.author_id for c in defect.comments}
        user_map = await self._load_user_names(user_ids)
        activity_rows = await self._defects.list_activity(defect_id=defect.id)

        return DefectDetailRead(
            **base.model_dump(),
            comments=[
                DefectCommentRead(
                    id=c.id,
                    defect_id=c.defect_id,
                    author_id=c.author_id,
                    author_name=user_map.get(c.author_id),
                    body=c.body,
                    created_at=c.created_at,
                )
                for c in defect.comments
            ],
            attachments=[DefectAttachmentRead.model_validate(a) for a in defect.attachments],
            activity=[
                DefectActivityRead(
                    id=log.id,
                    user_id=log.user_id,
                    actor_name=actor_name,
                    action=log.action,
                    metadata_json=log.metadata_json,
                    created_at=log.created_at,
                )
                for log, actor_name in activity_rows
            ],
        )

    async def update_defect(
        self,
        *,
        user: User,
        defect_id: uuid.UUID,
        payload: DefectUpdateRequest,
    ) -> DefectDetailRead:
        defect = await self._defects.get_by_id(defect_id)
        if defect is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Defect not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=defect.project_id)

        fields_set = payload.model_fields_set
        await self._validate_links(
            project_id=defect.project_id,
            assigned_to=payload.assigned_to if "assigned_to" in fields_set else None,
            test_case_id=payload.test_case_id if "test_case_id" in fields_set else None,
            test_run_id=payload.test_run_id if "test_run_id" in fields_set else None,
            test_result_id=None,
        )
        changed: list[str] = []
        if payload.title is not None:
            defect.title = payload.title.strip()
            changed.append("title")
        if payload.description is not None:
            defect.description = payload.description.strip()
            changed.append("description")
        if payload.steps_to_reproduce is not None:
            defect.steps_to_reproduce = payload.steps_to_reproduce.strip()
            changed.append("steps_to_reproduce")
        if payload.expected_behavior is not None:
            defect.expected_behavior = payload.expected_behavior.strip()
            changed.append("expected_behavior")
        if payload.actual_behavior is not None:
            defect.actual_behavior = payload.actual_behavior.strip()
            changed.append("actual_behavior")
        if payload.severity is not None:
            defect.severity = payload.severity.value
            changed.append("severity")
        if payload.priority is not None:
            defect.priority = payload.priority.value
            changed.append("priority")
        if "assigned_to" in fields_set:
            defect.assigned_to = payload.assigned_to
            changed.append("assigned_to")
        if "test_case_id" in fields_set:
            defect.test_case_id = payload.test_case_id
            changed.append("test_case_id")
        if "test_run_id" in fields_set:
            defect.test_run_id = payload.test_run_id
            changed.append("test_run_id")

        if changed:
            await self._logs.record(
                user_id=user.id,
                action="defect.updated",
                entity_type="defect",
                entity_id=defect.id,
                metadata={"fields": changed},
            )
            await self._session.commit()
        return await self.get_defect_detail(user=user, defect_id=defect.id)

    async def transition_defect(
        self,
        *,
        user: User,
        defect_id: uuid.UUID,
        payload: DefectTransitionRequest,
    ) -> DefectDetailRead:
        defect = await self._defects.get_by_id(defect_id)
        if defect is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Defect not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=defect.project_id)

        old_status = defect.status
        try:
            new_status = DefectStateMachine.validate_transition(old_status, payload.target_status)
        except InvalidDefectTransitionError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(exc),
            ) from exc

        defect.status = new_status.value
        note = payload.comment.strip()
        if note:
            await self._defects.add_comment(
                defect_id=defect.id,
                author_id=user.id,
                body=f"[{old_status} → {new_status.value}] {note}",
            )
        await self._logs.record(
            user_id=user.id,
            action="defect.status_changed",
            entity_type="defect",
            entity_id=defect.id,
            metadata={"from": old_status, "to": new_status.value},
        )
        await self._session.commit()
        return await self.get_defect_detail(user=user, defect_id=defect.id)

    async def delete_defect(self, *, user: User, defect_id: uuid.UUID) -> None:
        defect = await self._defects.get_by_id(defect_id)
        if defect is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Defect not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=defect.project_id)

        storage_root = Path(self._settings.artifact_storage_dir).resolve()
        paths = [a.storage_path for a in defect.attachments]
        await self._logs.record(
            user_id=user.id,
            action="defect.deleted",
            entity_type="defect",
            entity_id=defect.id,
            metadata={"code": defect.code},
        )
        await self._defects.delete(defect)
        await self._session.commit()

        for rel in paths:
            fp = (storage_root / rel).resolve()
            if fp.is_relative_to(storage_root) and fp.exists():
                with contextlib.suppress(OSError):
                    fp.unlink()

    async def add_comment(
        self,
        *,
        user: User,
        defect_id: uuid.UUID,
        payload: DefectCommentCreateRequest,
    ) -> DefectCommentRead:
        defect = await self._defects.get_by_id(defect_id)
        if defect is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Defect not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=defect.project_id)

        comment = await self._defects.add_comment(
            defect_id=defect.id,
            author_id=user.id,
            body=payload.body,
        )
        await self._logs.record(
            user_id=user.id,
            action="defect.comment_added",
            entity_type="defect",
            entity_id=defect.id,
            metadata={"comment_id": str(comment.id)},
        )
        await self._session.commit()
        return DefectCommentRead(
            id=comment.id,
            defect_id=comment.defect_id,
            author_id=comment.author_id,
            author_name=user.full_name,
            body=comment.body,
            created_at=comment.created_at,
        )

    async def upload_attachment(
        self,
        *,
        user: User,
        defect_id: uuid.UUID,
        filename: str,
        mime_type: str,
        content: bytes,
    ) -> DefectAttachmentRead:
        defect = await self._defects.get_by_id(defect_id)
        if defect is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Defect not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=defect.project_id)

        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded attachment is empty.",
            )
        if len(content) > MAX_ATTACHMENT_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Attachment exceeds the 5 MiB size limit.",
            )
        suffix = _detect_image_suffix(mime_type, content)
        storage_root = Path(self._settings.artifact_storage_dir).resolve()
        dest_root = (storage_root / "defects").resolve()
        dest_root.mkdir(parents=True, exist_ok=True)
        rel_name = f"defects/{uuid.uuid4().hex}{suffix}"
        dest = (storage_root / rel_name).resolve()
        if not dest.is_relative_to(storage_root):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsafe attachment storage path.",
            )
        dest.write_bytes(content)

        safe_label = Path(filename).name[:200] if filename else f"screenshot{suffix}"
        att = await self._defects.add_attachment(
            defect_id=defect.id,
            uploaded_by=user.id,
            original_filename=safe_label,
            storage_path=rel_name,
            mime_type=mime_type.split(";", 1)[0].strip().lower(),
            size_bytes=len(content),
        )
        await self._logs.record(
            user_id=user.id,
            action="defect.attachment_added",
            entity_type="defect",
            entity_id=defect.id,
            metadata={"filename": safe_label, "size_bytes": len(content)},
        )
        await self._session.commit()
        return DefectAttachmentRead.model_validate(att)

    async def resolve_attachment_file(
        self,
        *,
        user: User,
        attachment_id: uuid.UUID,
    ) -> tuple[DefectAttachment, Path]:
        att = await self._defects.get_attachment(attachment_id)
        if att is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attachment not found.",
            )
        defect = await self._session.get(Defect, att.defect_id)
        if defect is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Defect not found.")
        await self._projects.get_project_authorized(user=user, project_id=defect.project_id)

        storage_root = Path(self._settings.artifact_storage_dir).resolve()
        file_path = (storage_root / att.storage_path).resolve()
        if not file_path.is_relative_to(storage_root) or not file_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attachment file missing on disk.",
            )
        return att, file_path

    async def delete_attachment(self, *, user: User, attachment_id: uuid.UUID) -> None:
        att = await self._defects.get_attachment(attachment_id)
        if att is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attachment not found.",
            )
        defect = await self._session.get(Defect, att.defect_id)
        if defect is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Defect not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=defect.project_id)

        storage_root = Path(self._settings.artifact_storage_dir).resolve()
        fp = (storage_root / att.storage_path).resolve()
        await self._logs.record(
            user_id=user.id,
            action="defect.attachment_deleted",
            entity_type="defect",
            entity_id=defect.id,
            metadata={"filename": att.original_filename},
        )
        await self._defects.delete_attachment(att)
        await self._session.commit()
        if fp.is_relative_to(storage_root) and fp.exists():
            with contextlib.suppress(OSError):
                fp.unlink()

    async def _load_result_context(
        self,
        *,
        user: User,
        result_id: uuid.UUID,
        require_write: bool = False,
    ) -> tuple[TestResult, TestRun, Project, TestCase | None]:
        stmt = (
            select(TestResult)
            .where(TestResult.id == result_id)
            .options(selectinload(TestResult.artifacts))
        )
        result = (await self._session.execute(stmt)).scalar_one_or_none()
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Test result not found.",
            )
        run = await self._session.get(TestRun, result.test_run_id)
        if run is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test run not found.")
        if require_write:
            project = await self._projects.ensure_project_write_access(
                user=user,
                project_id=run.project_id,
            )
        else:
            project = await self._projects.get_project_authorized(
                user=user,
                project_id=run.project_id,
            )
        case: TestCase | None = None
        if result.test_case_id is not None:
            c_stmt = (
                select(TestCase)
                .where(TestCase.id == result.test_case_id)
                .options(selectinload(TestCase.steps))
            )
            case = (await self._session.execute(c_stmt)).scalar_one_or_none()
        return result, run, project, case

    async def _validate_links(
        self,
        *,
        project_id: uuid.UUID,
        assigned_to: uuid.UUID | None,
        test_case_id: uuid.UUID | None,
        test_run_id: uuid.UUID | None,
        test_result_id: uuid.UUID | None,
    ) -> None:
        if assigned_to is not None:
            target_user = await self._session.get(User, assigned_to)
            if target_user is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Assigned developer account not found.",
                )
        if test_case_id is not None:
            tc = await self._session.get(TestCase, test_case_id)
            if tc is None or tc.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Related test case not found in this project.",
                )
        if test_run_id is not None:
            tr = await self._session.get(TestRun, test_run_id)
            if tr is None or tr.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Related test run not found in this project.",
                )
        if test_result_id is not None:
            tres = await self._session.get(TestResult, test_result_id)
            if tres is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Related test result not found.",
                )

    async def _load_user_names(self, user_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not user_ids:
            return {}
        rows = (
            await self._session.execute(
                select(User.id, User.full_name).where(User.id.in_(user_ids))
            )
        ).all()
        return {row[0]: row[1] for row in rows}

    async def _enrich_many(self, defects: list[Defect], project: Project) -> list[DefectRead]:
        if not defects:
            return []
        user_ids: set[uuid.UUID] = set()
        case_ids: set[uuid.UUID] = set()
        run_ids: set[uuid.UUID] = set()
        for d in defects:
            user_ids.add(d.reported_by)
            if d.assigned_to:
                user_ids.add(d.assigned_to)
            if d.test_case_id:
                case_ids.add(d.test_case_id)
            if d.test_run_id:
                run_ids.add(d.test_run_id)

        user_map = await self._load_user_names(user_ids)
        case_map: dict[uuid.UUID, tuple[str, str]] = {}
        if case_ids:
            c_rows = (
                await self._session.execute(
                    select(TestCase.id, TestCase.code, TestCase.title).where(
                        TestCase.id.in_(case_ids)
                    )
                )
            ).all()
            case_map = {r[0]: (r[1], r[2]) for r in c_rows}
        run_map: dict[uuid.UUID, str] = {}
        if run_ids:
            r_rows = (
                await self._session.execute(
                    select(TestRun.id, TestRun.name).where(TestRun.id.in_(run_ids))
                )
            ).all()
            run_map = {r[0]: r[1] for r in r_rows}

        out: list[DefectRead] = []
        for d in defects:
            case_info = case_map.get(d.test_case_id) if d.test_case_id else None
            out.append(
                DefectRead(
                    id=d.id,
                    project_id=d.project_id,
                    project_name=project.name,
                    code=d.code,
                    title=d.title,
                    description=d.description,
                    steps_to_reproduce=d.steps_to_reproduce,
                    expected_behavior=d.expected_behavior,
                    actual_behavior=d.actual_behavior,
                    severity=DefectSeverity(d.severity),
                    priority=DefectPriority(d.priority),
                    status=DefectStatus(d.status),
                    test_case_id=d.test_case_id,
                    test_case_code=case_info[0] if case_info else None,
                    test_case_title=case_info[1] if case_info else None,
                    test_run_id=d.test_run_id,
                    test_run_name=run_map.get(d.test_run_id) if d.test_run_id else None,
                    test_result_id=d.test_result_id,
                    reported_by=d.reported_by,
                    reporter_name=user_map.get(d.reported_by),
                    assigned_to=d.assigned_to,
                    assignee_name=user_map.get(d.assigned_to) if d.assigned_to else None,
                    allowed_transitions=DefectStateMachine.allowed_next(d.status),
                    comment_count=len(d.comments),
                    attachment_count=len(d.attachments),
                    created_at=d.created_at,
                    updated_at=d.updated_at,
                )
            )
        return out
