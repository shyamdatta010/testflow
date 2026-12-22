"""Domain service orchestrating AI test generation, rate limiting & human-reviewed acceptance."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.ai_job import AIGenerationJob
from app.models.enums import (
    ExecutionType,
    TestCaseType,
    TestSource,
    TestStatus,
)
from app.models.user import User
from app.repositories.testing_repo import TestCaseRepository, TestSuiteRepository
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.ai import (
    AIAcceptRequest,
    AIAcceptResponse,
    AIGenerateRequest,
    AIJobRead,
)
from app.schemas.testing import TestStepDTO
from app.services.ai_adapter import (
    AIMalformedOutputError,
    AIRateLimitedError,
    AITestGenerator,
    AIUnavailableError,
    AIUnconfiguredError,
)
from app.services.ai_rate_limiter import SlidingWindowRateLimiter
from app.services.project_service import ProjectService


class AIGenerationService:
    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        generator: AITestGenerator,
        rate_limiter: SlidingWindowRateLimiter,
    ) -> None:
        self._session = session
        self._settings = settings
        self._generator = generator
        self._rate_limiter = rate_limiter
        self._projects = ProjectService(session)
        self._cases = TestCaseRepository(session)
        self._suites = TestSuiteRepository(session)
        self._logs = ActivityLogRepository(session)

    async def generate_drafts(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        payload: AIGenerateRequest,
    ) -> AIJobRead:
        project = await self._projects.get_project_authorized(user=user, project_id=project_id)

        allowed, retry_after = self._rate_limiter.check_and_record(str(user.id))
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"AI generation rate limit reached. Try again in {retry_after} second(s)."
                ),
                headers={"Retry-After": str(retry_after)},
            )

        summary = " ".join(payload.content.split())[:200]
        try:
            batch = await self._generator.generate(payload)
        except AIUnconfiguredError as exc:
            await self._record_failed_job(project.id, user.id, payload, summary, str(exc))
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        except AIRateLimitedError as exc:
            await self._record_failed_job(project.id, user.id, payload, summary, str(exc))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=str(exc),
            ) from exc
        except AIMalformedOutputError as exc:
            await self._record_failed_job(project.id, user.id, payload, summary, str(exc))
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc
        except AIUnavailableError as exc:
            await self._record_failed_job(project.id, user.id, payload, summary, str(exc))
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        drafts = [case.model_dump(mode="json") for case in batch.test_cases]
        job = AIGenerationJob(
            project_id=project.id,
            user_id=user.id,
            input_type=payload.input_type,
            source_summary=summary,
            model_name=self._settings.gemini_model,
            techniques_json=list(payload.techniques),
            scenario_types_json=list(payload.scenario_types),
            status="completed",
            generated_count=len(drafts),
            accepted_count=0,
            drafts_json=drafts,
            error_message=None,
        )
        self._session.add(job)
        await self._session.flush()
        await self._logs.record(
            user_id=user.id,
            action="ai.drafts_generated",
            entity_type="ai_job",
            entity_id=job.id,
            metadata={
                "project_id": str(project.id),
                "model": self._settings.gemini_model,
                "count": len(drafts),
            },
        )
        await self._session.commit()
        await self._session.refresh(job)
        return AIJobRead.model_validate(job)

    async def list_jobs(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        limit: int = 20,
    ) -> list[AIJobRead]:
        await self._projects.get_project_authorized(user=user, project_id=project_id)
        stmt = (
            select(AIGenerationJob)
            .where(AIGenerationJob.project_id == project_id)
            .order_by(AIGenerationJob.created_at.desc())
            .limit(limit)
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return [AIJobRead.model_validate(row) for row in rows]

    async def accept_drafts(
        self,
        *,
        user: User,
        job_id: uuid.UUID,
        payload: AIAcceptRequest,
    ) -> AIAcceptResponse:
        job = await self._session.get(AIGenerationJob, job_id)
        if job is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="AI generation job not found.",
            )
        project = await self._projects.get_project_authorized(
            user=user,
            project_id=job.project_id,
        )
        if payload.suite_id is not None:
            suite = await self._suites.get_by_id(payload.suite_id)
            if suite is None or suite.project_id != project.id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Target test suite not found in this project.",
                )

        created_codes: list[str] = []
        created_ids: list[uuid.UUID] = []

        for item in payload.approved_cases:
            code = await self._cases.next_code(project_id=project.id, project_key=project.key)
            tags = ["ai-reviewed", item.scenario_type]
            if item.technique != "general":
                tags.append(item.technique)

            description = item.description.strip()
            if item.input_data.strip():
                description += f"\n\nInput Data: {item.input_data.strip()}"
            if item.analysis_note.strip():
                description += f"\nAnalysis ({item.technique}): {item.analysis_note.strip()}"

            step_dtos = [
                TestStepDTO(
                    step_order=idx,
                    action=s.action.strip()[:48] or "verify",
                    selector="",
                    input_value=f"{s.action}: {s.input_data}".strip(": "),
                    expected_value=s.expected_outcome.strip(),
                )
                for idx, s in enumerate(item.steps, start=1)
            ]

            # Safety invariant: AI-generated cases ALWAYS save as manual DRAFT records
            # requiring explicit human review before activation or automation.
            created = await self._cases.create(
                project_id=project.id,
                suite_id=payload.suite_id,
                code=code,
                title=item.title,
                description=description.strip(),
                case_type=TestCaseType.MANUAL.value,
                category=item.category.value,
                execution_type=ExecutionType.MANUAL.value,
                priority=item.priority.value,
                status=TestStatus.DRAFT.value,
                tags=tags,
                source=TestSource.AI_GENERATED.value,
                preconditions=item.preconditions.strip(),
                expected_result=item.expected_result.strip(),
                request_config=None,
                created_by=user.id,
                steps=step_dtos,
            )
            created_codes.append(code)
            created_ids.append(created.id)

        job.accepted_count += len(created_ids)
        await self._logs.record(
            user_id=user.id,
            action="ai.drafts_accepted",
            entity_type="ai_job",
            entity_id=job.id,
            metadata={"accepted_codes": created_codes, "count": len(created_ids)},
        )
        await self._session.commit()
        return AIAcceptResponse(
            job_id=job.id,
            accepted_count=len(created_ids),
            created_codes=created_codes,
            created_ids=created_ids,
        )

    async def _record_failed_job(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: AIGenerateRequest,
        summary: str,
        error_message: str,
    ) -> None:
        job = AIGenerationJob(
            project_id=project_id,
            user_id=user_id,
            input_type=payload.input_type,
            source_summary=summary,
            model_name=self._settings.gemini_model,
            techniques_json=list(payload.techniques),
            scenario_types_json=list(payload.scenario_types),
            status="failed",
            generated_count=0,
            accepted_count=0,
            drafts_json=[],
            error_message=error_message[:1000],
        )
        self._session.add(job)
        await self._logs.record(
            user_id=user_id,
            action="ai.generation_failed",
            entity_type="project",
            entity_id=project_id,
            metadata={"reason": error_message[:200]},
        )
        await self._session.commit()

