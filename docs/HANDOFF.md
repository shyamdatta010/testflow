# Shared Project Handoff — TestFlow (`v1.5.0`, Cycle 2)

> **Shared Context Document (ChatGPT ↔ Antigravity):** Concise single source of truth so planning and implementation assistants stay aligned without reading the full codebase. **Security rule: NEVER store passwords, API keys, JWTs, refresh tokens, cookies, or secrets in this file.**

**Last Updated:** `2026-12-23`  
**Project Root:** `C:\Users\shyam\.gemini\antigravity\scratch\testflow`  
**Current Version:** `1.5.0` (Gemini AI Generator Audited & Upgraded; `QA-BUG-006` & `QA-BUG-007` CLOSED)  
**GitHub Remote:** https://github.com/shyamdatta010/testflow (**Public**, `main` tracking `origin/main` @ `c343415` prior to AI upgrade commit)

---

## 1. Project Objective
Build **TestFlow — Automated Software Testing and Quality Assurance Platform** as a 12-week university Software Engineering project (Windows 11, FOSS-first, zero paid cloud services): unify project/suite/case management, **audited Gemini AI test generation (`gemini-helium`, EP/BVA/decision table/state transition, RTM linking, duplicate detection)**, versioned JSON (`1.0`) + CSV import/export (`FR-016`, `QA-BUG-007` CLOSED), 4-role RBAC incl. read-only `Viewer` (`QA-BUG-006` CLOSED), requirements management & live end-to-end RTM, interactive manual test execution with mixed-suite semantics, automated web (Playwright Chromium) and API (HTTPX) test execution, 7-state defect tracking, and live database-backed QA analytics/PDF reporting while strictly preserving the locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`).

## 2. Current Development Phase
**Cycle 2 — Gemini AI Test Case Generator Audit & Upgrade (`v1.5.0`) COMPLETE (mocked + offline E2E verified; live Gemini call pending user key & approval).** Phase 12 live Docker/PG16 verification remains blocked on elevated `wsl --install --no-distribution` + Windows reboot.

## 3. Technology Stack
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4, React Router v7, Recharts v3, Lucide icons, Vitest + `@vitest/coverage-v8@2.1.9`, ESLint, Prettier (`17` lazy-loaded pages).
- **Backend:** Python `3.12.10`, `uv 0.12.10`, FastAPI, Pydantic v2, SQLAlchemy 2 Async ORM, Alembic, HTTPX, Argon2id (`argon2-cffi`), PyJWT, Playwright (Chromium `v1260`), **`google-genai==3.12.0` (`interactions_v1`, default `gemini-helium`)**, `reportlab==5.1.3`, Pytest + `pytest-cov`, `pip-audit 2.10.1`, Ruff, mypy (`84` `.py` files).
- **Database:** PostgreSQL 16 (prod / Docker Compose) + portable async SQLite for tests and zero-Docker local demo (`24` ORM tables at Alembic head `0011_viewer_role`).

## 4. Approved Architectural Decisions
- **Gemini SDK & Model Audit (`v1.5.0`):** Verified `google-genai 3.12.0` and stable Interactions API `v1` (`store=False`). `gemini-4-hydrogen` remains valid/active, but official docs recommend **`gemini-helium`** for new workloads → updated default `GEMINI_MODEL=gemini-helium` (still env-configurable).
- **Flat Provider JSON Schema:** `TextResponseFormat` warns nested `maxItems` can cause `400 INVALID_ARGUMENT`; `_build_provider_json_schema()` sends a flat schema without `$defs`/`$ref`/`maxItems` while backend strictly enforces `AIGeneratedBatch.model_validate_json()`.
- **Auth Error Isolation:** Invalid Gemini credentials map to HTTP `502` (never `401`) so frontend `AuthContext` never mistakes AI key errors for user JWT expiry.
- **Safety Invariant:** Accepted AI drafts always save as `source="ai_generated"`, `type="manual"`, `execution_type="manual"`, `status="draft"`; never auto-executed.

## 5. Completed Features
- **Gemini AI Test Case Generator Audit & Upgrade (`v1.5.0`):** All 4 scenarios (`positive`, `negative`, `boundary`, `edge_case`), all 4 structured strategies (`equivalence_partitioning`, `boundary_value_analysis`, `decision_table`, `state_transition`), requirement-linked prompt & automatic RTM linking (`requirement_test_cases`), live duplicate detection (existing project cases + intra-batch, `skip`/`create_new` on accept), distinct error mapping (`503`/`502`/`504`/`429`), SDK/model status metadata, honest local `.env` offline banner, and `docs/AI_MODULE.md` setup guide.
- **Previously Completed (`v1.0.0`–`v1.4.0`):** JSON (`1.0`) + CSV Import/Export (`QA-BUG-007`), Read-only `Viewer` RBAC (`QA-BUG-006`), Manual Test Execution & Mixed Suites (`0010_manual_execution`), Requirements & RTM (`0009_requirements_rtm`), Auth & RBAC, Projects/Suites/Cases, Automated Execution Engine, API Testing Studio, Web Automation Builder, 7-state Defect Tracker, Live Analytics/Reports/Logs.

## 6. Pending Features / Deferred Backlog
- **Live Gemini API Verification (Awaiting User Approval):** Configure `GEMINI_API_KEY` locally in `.env` (never paste in chat) and explicitly approve a single low-cost live test call.
- **Phase 12 Steps `5.1–5.8` (Host-Blocked):** Enable WSL 2 (`wsl --install --no-distribution` in Admin PowerShell + reboot), start Docker Desktop, build images, start PG16, run Alembic `0001→0011`, verify `pg_indexes`, run `EXPLAIN ANALYZE`, test Docker backup/restore & prod smoke tests.
- **Remaining Minor Items:** `QA-UX-001`, `QA-A11Y-002`, `QA-UI-002`, `QA-UI-003`, `QA-SEC-006` (`pillow 13.0.0` unreachable advisory), `QA-COV-001` (frontend `68.59%` stmts vs `70%` stretch; branches **`71.63%`**).

## 7. Files Created
- `frontend/src/features/ai-generator/AiGenerator.test.tsx`
- `docs/assets/audit/13_ai_generator_strategies.png`

## 8. Files Modified
- Backend: `app/core/config.py`, `app/core/exceptions.py`, `app/schemas/ai.py`, `app/services/ai_adapter.py`, `app/services/ai_service.py`, `app/api/v1/endpoints/ai.py`, `tests/test_ai_generator.py`.
- Frontend: `src/lib/aiGeneratorApi.ts`, `src/features/ai-generator/AiTestGeneratorPage.tsx`.
- Config templates: `.env.example`, `.env.production.example`.
- Docs: `docs/AI_MODULE.md`, `docs/API_SPECIFICATION.md` (`v1.5.0`), `docs/TEST_REPORT.md` (§15), `docs/TASKS.md`, `docs/PROGRESS.md`, `docs/HANDOFF.md`.

## 9. Database Changes
- None required (Alembic head remains `0011_viewer_role`, `24` ORM tables; reuses `ai_generation_jobs` and `requirement_test_cases`).

## 10. API Changes
- Extended `GET /ai/status` with `sdk_version`, `api_surface`, `supported_techniques`, `supported_scenarios`, `default_model_note`.
- Extended `POST /projects/{project_id}/ai/generate-test-cases` with `decision_table`, `state_transition`, `requirement_ids`, live `duplicate_matches`/`duplicate_count`, and HTTP `504` timeout mapping.
- Extended `POST /ai/jobs/{job_id}/accept` with `requirement_ids`, `duplicate_strategy` (`skip` \| `create_new`), `skipped_count`, `skipped_titles`, `linked_requirement_count`.

## 11. Commands Executed
- Backend: `ruff format .`, `ruff check .`, `mypy app`, `pytest --cov=app --cov-report=term-missing`
- Frontend: `npm run format`, `npx tsc -b --noEmit`, `npm run lint`, `npx vitest run --coverage`, `npm run build`
- Live E2E: `qa_ai_browser.py` (offline mode, zero paid API calls)

## 12. Actual Test Results (`2026-12-23`)
- **Backend:** Ruff `0` errors, mypy `0` errors (`84` files), **`pytest --cov=app`: `56 passed, 17 warnings` · `89%` (`5,629 / 6,346` statements)** (`ai_service.py` `93%`, `schemas/ai.py` `99%`).
- **Frontend:** Prettier/ESLint/`tsc -b` **`0` errors, `0` warnings**; **`vitest run --coverage`: `7` files / `22/22` passed · `68.59%` stmts · `71.63%` branches**; `vite build` `5.43s`.
- **Live Playwright Offline E2E (`qa_ai_browser.py`):** **`7 / 7` PASS**, `0` failures, `0` page errors.
- **Live Gemini API Test:** **PENDING** (awaiting user local `GEMINI_API_KEY` & approval).

## 13. Known Bugs / Warnings
- **`QA-BUG-006` & `QA-BUG-007`: CLOSED.**
- Non-blocking Pytest warnings (17): `PytestCollectionWarning` on ORM classes named `TestRun`/`TestResult`/`TestCase` and `httpx` per-request `cookies=<...>` deprecation.

## 14. Current Blockers
- **Live AI verification:** Awaits user configuring `GEMINI_API_KEY` in local `.env` and approving a single low-cost request.
- **Phase 12 Docker/PG16:** Awaits elevated `wsl --install --no-distribution` + Windows reboot + Docker Desktop startup.

## 15. Security Concerns
- `GEMINI_API_KEY` stays strictly backend-only (`.env`, gitignored); never echoed in errors, logs, or responses; `store=False` enabled; prompt inputs wrapped in `UNTRUSTED DATA` delimiters; `Viewer` blocked `403`.

## 16. Decisions Requiring User Approval
1. Configure `GEMINI_API_KEY` locally in `.env` and approve a single low-cost live generation call if live AI verification is desired.
2. **WSL 2 install & reboot** to complete Phase 12 Docker/PG16 verification.

## 17. Recommended Next Task
1. Either run a **single user-approved live Gemini verification call** after local `.env` setup, or enable **WSL 2** (`wsl --install --no-distribution` in Admin PowerShell + reboot) to complete Phase 12 live Docker/PG16 verification.
