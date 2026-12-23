"""Domain service orchestrating AI test generation, duplicate detection, RTM links & review."""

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
from app.models.testing import TestCase
from app.models.user import User
from app.repositories.requirement_repo import RequirementRepository
from app.repositories.testing_repo import TestCaseRepository, TestSuiteRepository
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.ai import (
    AIAcceptRequest,
    AIAcceptResponse,
    AIDuplicateMatch,
    AIGenerateRequest,
    AIJobRead,
    AIRequirementContext,
)
from app.schemas.testing import TestStepDTO
from app.services.ai_adapter import (
    AIAuthenticationError,
    AIMalformedOutputError,
    AIModelUnavailableError,
    AIRateLimitedError,
    AITestGenerator,
    AITimeoutError,
    AIUnavailableError,
    AIUnconfiguredError,
)
from app.services.ai_rate_limiter import SlidingWindowRateLimiter
from app.services.project_service import ProjectService


def _normalize_title(title: str) -> str:
    return " ".join(title.strip().lower().split())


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
        self._requirements = RequirementRepository(session)
        self._logs = ActivityLogRepository(session)

    async def _load_existing_titles(
        self, project_id: uuid.UUID
    ) -> dict[str, tuple[uuid.UUID, str, str]]:
        stmt = select(TestCase.id, TestCase.code, TestCase.title).where(
            TestCase.project_id == project_id
        )
        rows = (await self._session.execute(stmt)).all()
        mapping: dict[str, tuple[uuid.UUID, str, str]] = {}
        for case_id, code, title in rows:
            key = _normalize_title(str(title))
            if key and key not in mapping:
                mapping[key] = (case_id, str(code), str(title))
        return mapping

    def _compute_duplicates(
        self,
        drafts: list[dict[str, object]],
        existing_titles: dict[str, tuple[uuid.UUID, str, str]],
    ) -> list[AIDuplicateMatch]:
        matches: list[AIDuplicateMatch] = []
        seen_in_batch: dict[str, int] = {}
        for idx, draft in enumerate(drafts):
            raw_title = str(draft.get("title", ""))
            norm = _normalize_title(raw_title)
            if not norm:
                continue
            if norm in existing_titles:
                case_id, code, existing_title = existing_titles[norm]
                matches.append(
                    AIDuplicateMatch(
                        draft_index=idx,
                        existing_case_id=case_id,
                        existing_code=code,
                        existing_title=existing_title,
                        reason="existing_project_case",
                    )
                )
            elif norm in seen_in_batch:
                matches.append(
                    AIDuplicateMatch(
                        draft_index=idx,
                        existing_case_id=None,
                        existing_code=None,
                        existing_title=raw_title,
                        reason="duplicate_in_batch",
                    )
                )
            else:
                seen_in_batch[norm] = idx
        return matches

    async def _resolve_project_requirements(
        self,
        *,
        project_id: uuid.UUID,
        requirement_ids: list[uuid.UUID],
    ) -> list[AIRequirementContext]:
        if not requirement_ids:
            return []
        contexts: list[AIRequirementContext] = []
        for req_id in dict.fromkeys(requirement_ids):
            req = await self._requirements.get_by_id(req_id)
            if req is None or req.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="One or more selected requirements do not belong to this project.",
                )
            contexts.append(
                AIRequirementContext(
                    id=req.id,
                    code=req.code,
                    title=req.title,
                    category=req.category,
                    description=req.description,
                    acceptance_criteria=req.acceptance_criteria,
                )
            )
        return contexts

    def _to_job_read(
        self,
        job: AIGenerationJob,
        existing_titles: dict[str, tuple[uuid.UUID, str, str]],
    ) -> AIJobRead:
        base = AIJobRead.model_validate(job)
        matches = self._compute_duplicates(base.drafts_json, existing_titles)
        return base.model_copy(
            update={
                "duplicate_matches": matches,
                "duplicate_count": len(matches),
            }
        )

    async def generate_drafts(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        payload: AIGenerateRequest,
    ) -> AIJobRead:
        project = await self._projects.ensure_project_write_access(user=user, project_id=project_id)
        req_contexts = await self._resolve_project_requirements(
            project_id=project.id,
            requirement_ids=payload.requirement_ids,
        )

        allowed, retry_after = self._rate_limiter.check_and_record(str(user.id))
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"AI generation rate limit reached. Try again in {retry_after} second(s).",
                headers={"Retry-After": str(retry_after)},
            )

        summary = " ".join(payload.content.split())[:200]
        try:
            batch = await self._generator.generate(payload, requirements=req_contexts or None)
        except AIUnconfiguredError as exc:
            await self._record_failed_job(project.id, user.id, payload, summary, str(exc))
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        except AIAuthenticationError as exc:
            # Return 502 (not 401) so AuthContext never confuses AI key errors with JWT expiry.
            await self._record_failed_job(project.id, user.id, payload, summary, str(exc))
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc
        except AIModelUnavailableError as exc:
            await self._record_failed_job(project.id, user.id, payload, summary, str(exc))
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        except AITimeoutError as exc:
            await self._record_failed_job(project.id, user.id, payload, summary, str(exc))
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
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

        # Ensure any explicitly requested requirement codes are valid project codes
        allowed_req_codes = {rc.code.upper() for rc in req_contexts}
        drafts: list[dict[str, object]] = []
        for case in batch.test_cases:
            dumped = case.model_dump(mode="json")
            if allowed_req_codes:
                raw_codes = [c.strip().upper() for c in case.requirement_codes if c.strip()]
                matched = [c for c in raw_codes if c in allowed_req_codes]
                dumped["requirement_codes"] = matched or sorted(allowed_req_codes)
            drafts.append(dumped)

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
                "linked_requirement_count": len(req_contexts),
            },
        )
        await self._session.commit()
        await self._session.refresh(job)
        existing_titles = await self._load_existing_titles(project.id)
        return self._to_job_read(job, existing_titles)

    async def list_jobs(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        limit: int = 20,
    ) -> list[AIJobRead]:
        await self._projects.ensure_project_write_access(user=user, project_id=project_id)
        stmt = (
            select(AIGenerationJob)
            .where(AIGenerationJob.project_id == project_id)
            .order_by(AIGenerationJob.created_at.desc())
            .limit(limit)
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        existing_titles = await self._load_existing_titles(project_id)
        return [self._to_job_read(row, existing_titles) for row in rows]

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
        project = await self._projects.ensure_project_write_access(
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

        # Validate any explicitly passed requirement IDs belong to this project
        req_contexts = await self._resolve_project_requirements(
            project_id=project.id,
            requirement_ids=payload.requirement_ids,
        )
        explicit_req_ids = [rc.id for rc in req_contexts]
        req_code_to_id: dict[str, uuid.UUID] = {rc.code.upper(): rc.id for rc in req_contexts}

        existing_titles = await self._load_existing_titles(project.id)
        seen_titles = set(existing_titles.keys())

        created_codes: list[str] = []
        created_ids: list[uuid.UUID] = []
        skipped_titles: list[str] = []
        linked_requirement_count = 0

        for item in payload.approved_cases:
            norm = _normalize_title(item.title)
            if payload.duplicate_strategy == "skip" and norm in seen_titles:
                skipped_titles.append(item.title.strip())
                continue
            seen_titles.add(norm)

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

            # Resolve requirement links from draft requirement_codes and payload requirement_ids
            target_req_ids: list[uuid.UUID] = list(explicit_req_ids)
            for rcode in item.requirement_codes:
                norm_code = rcode.strip().upper()
                if not norm_code:
                    continue
                if norm_code in req_code_to_id:
                    target_req_ids.append(req_code_to_id[norm_code])
                else:
                    found = await self._requirements.get_by_code(project.id, norm_code)
                    if found is not None:
                        req_code_to_id[norm_code] = found.id
                        target_req_ids.append(found.id)

            for rid in dict.fromkeys(target_req_ids):
                linked_requirement_count += await self._requirements.add_links(
                    requirement_id=rid,
                    test_case_ids=[created.id],
                    linked_by=user.id,
                )

        job.accepted_count += len(created_ids)
        await self._logs.record(
            user_id=user.id,
            action="ai.drafts_accepted",
            entity_type="ai_job",
            entity_id=job.id,
            metadata={
                "accepted_codes": created_codes,
                "count": len(created_ids),
                "skipped_count": len(skipped_titles),
                "linked_requirement_count": linked_requirement_count,
            },
        )
        await self._session.commit()
        return AIAcceptResponse(
            job_id=job.id,
            accepted_count=len(created_ids),
            created_codes=created_codes,
            created_ids=created_ids,
            skipped_count=len(skipped_titles),
            skipped_titles=skipped_titles,
            linked_requirement_count=linked_requirement_count,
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
