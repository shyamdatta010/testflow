# TestFlow — 50 Project-Specific University Viva Questions & Answers

**Project:** TestFlow — Automated Software Testing and Quality Assurance Platform (`v1.0.0`)  
**Companion Report:** [PROJECT_REPORT.md](PROJECT_REPORT.md)

Every answer reflects the **actual implemented code, verified test metrics, and honest limitations** of TestFlow `v1.0.0`.

---

## Part 1: Project Overview, Problem & SDLC (Q1–Q7)

### Q1. What is TestFlow, and what core problem does it solve?
TestFlow is a full-stack Automated Software Testing and QA Platform that unifies test case management, automated web testing (Playwright Chromium), Postman-inspired API testing (HTTPX), 7-state defect tracking, optional Gemini AI test case drafting, and live PDF/CSV QA reporting inside one locally deployable platform. It eliminates fragmented tooling (spreadsheets + disconnected API clients + separate bug trackers) and lowers the coding barrier for automated QA.

### Q2. Who are the target users of TestFlow?
Three RBAC roles are implemented: **Administrators (`admin`)** who manage users/roles and projects, **Testers (`tester`)** who author suites/cases, run automated tests, review AI drafts, and verify fixes, and **Developers (`developer`)** who inspect failed run evidence/screenshots, comment, and resolve assigned defects.

### Q3. Why did you follow an IEEE 29148-inspired SRS before coding?
Writing `docs/SRS.md` (`TF-SRS-001`) first ensured every functional (`FR-001`–`FR-044`) and non-functional (`NFR-001`–`NFR-017`) requirement had a unique ID, testable "shall/should/may" phrasing, MoSCoW priority, Given/When/Then acceptance criteria, and Requirements Traceability Matrix (RTM) linkage—reducing ambiguity and preventing scope creep.

### Q4. How did MoSCoW prioritization protect your 12-week schedule?
By classifying requirements into **Must Have** (`30` FRs / `12` NFRs), **Should Have** (`8` FRs / `4` NFRs), **Could Have** (`3` FRs), and **Won't Have** (`3` FRs / `1` NFR), core automation and defect tracking finished first while optional features like cron scheduling (`FR-026`), SSE streaming (`FR-043`), and distributed worker queues were explicitly deferred.

### Q5. Which SDLC methodology did you use and why?
An **Iterative and Incremental SDLC** informed by **Agile** vertical-slice delivery: Week 1 locked requirements, visual design tokens, and architecture; Weeks 2–10 delivered complete end-to-end slices (DB + migration + service + API + UI + tests) per module; Weeks 11–12 performed independent QA, security, and performance audits plus deployment packaging.

### Q6. Are there any gaps between your original SRS and the final implementation?
Yes—two documented deltas: (1) TestFlow implements **3 roles** (`admin`, `tester`, `developer`) instead of 4 roles (no read-only `Viewer` role, logged as `QA-BUG-006`); (2) test case import/export uses **CSV** with formula-injection protection rather than JSON (`FR-016`, `QA-BUG-007`). Optional `FR-026` (cron) and `FR-043` (SSE) are deferred.

### Q7. How did you ensure the platform remains completely free and usable without paid cloud services?
Every component uses free, open-source software (React, TypeScript, Vite, Tailwind, FastAPI, SQLAlchemy, Alembic, PostgreSQL/SQLite, Playwright, HTTPX, ReportLab, Pytest, Vitest). `scripts/start-demo.ps1` runs a zero-Docker local SQLite demo, and the core platform works 100% without a `GEMINI_API_KEY`.

---

## Part 2: Architecture, Design Patterns & SOLID (Q8–Q15)

### Q8. Why did you choose a Modular Monolith instead of Microservices (`ADR-001`)?
Microservices introduce service discovery, inter-service latency, distributed transactions, and heavy DevOps overhead disproportionate to a 12-week university project. A layered **modular monolith** keeps strict internal module boundaries (`api → services → repositories → models`) so heavy subsystems like the Playwright runner can be extracted later if needed.

### Q9. How do you enforce High Cohesion and Low Coupling in TestFlow?
- **High Cohesion:** Focused modules own one clear job—e.g., `url_guard.py` (SSRF validation), `defect_state_machine.py` (lifecycle transitions), `http_runner.py` (safe HTTP execution), `ai_rate_limiter.py` (throttling), `report_exporter.py` (PDF/CSV rendering).
- **Low Coupling:** Routers never query SQLAlchemy ORM models directly; third-party SDKs (`google-genai`, `playwright`) stay isolated behind protocols/executors; frontend routes are decoupled via `React.lazy()` code splitting.

### Q10. Give concrete examples of the SOLID principles in your codebase.
- **S (Single Responsibility):** `defect_state_machine.py` only checks valid state transitions; `defect_repo.py` only executes DB queries; `defect_service.py` orchestrates business rules.
- **O (Open/Closed):** Adding a new test runner implements `TestExecutor` without editing `runner.py`.
- **L (Liskov Substitution):** `ApiTestExecutor`, `PlaywrightWebExecutor`, and `ManualSkipExecutor` all honor the same `execute(...) -> ExecutionOutcome` contract.
- **I (Interface Segregation):** Narrow protocols (`AITestGenerator`, `TestExecutor`) expose only the methods consumers actually need.
- **D (Dependency Inversion):** `ai_service.py` depends on the `AITestGenerator` protocol, allowing `GeminiTestGenerator` in production and mock stubs in unit tests.

### Q11. Which Gang of Four design patterns are used in TestFlow?
1. **Strategy Pattern:** `TestExecutor` with `ApiTestExecutor`, `PlaywrightWebExecutor`, and `ManualSkipExecutor`.
2. **State Pattern:** `DefectStateMachine` validating allowed transitions across 7 states.
3. **Adapter Pattern:** `GeminiTestGenerator` adapting the `google-genai` SDK behind `AITestGenerator`.
4. **Repository Pattern:** `ProjectRepository`, `TestingRepository`, `DefectRepository`, `UserRepository`.
5. **Factory Pattern:** `create_app()` in `backend/app/main.py`.

### Q12. Why did you choose FastAPI over Django or Flask (`ADR-002`)?
FastAPI offers native `async`/`await` (ideal for concurrent HTTPX and Playwright I/O), automatic OpenAPI/Swagger documentation, strict runtime validation with Pydantic v2 DTOs, and clean dependency injection—without Django's synchronous monolith conventions or Flask's manual assembly.

### Q13. Why is `http_runner.py` shared between API Testing and `ApiTestExecutor`?
To uphold **DRY (Don't Repeat Yourself)** and guarantee security parity: both ad-hoc API Testing requests and automated API test cases inherit identical SSRF checks (`URLGuard`), `1 MiB` response truncation, `follow_redirects=False`, header redaction, timeouts, and 5 assertion evaluators.

### Q14. Why does TestFlow use React with TypeScript, Vite, and Tailwind CSS v4?
TypeScript catches API contract mismatches at compile time, Vite gives instant HMR and optimized Rollup chunk splitting (`310.65 kB` initial JS), and Tailwind v4 `@theme` tokens cleanly lock the approved dark monochrome palette (`#09090B`, `#18181A`, `#28282A`, `#27272A`) across all 16 pages.

### Q15. What are ADRs, and why did you maintain `docs/DECISIONS.md`?
Architecture Decision Records (`ADR-001`–`ADR-011`) capture *context*, *decision*, *alternatives rejected*, and *consequences* for major technical choices—preventing forgotten rationale and supporting software maintenance and viva defense.

---

## Part 3: Database Design & Migrations (Q16–Q21)

### Q16. How many tables does TestFlow have, and how are they organized?
**19 normalized SQLAlchemy 2 ORM tables**: identity (`users`, `refresh_tokens`), workspace (`projects`, `project_members`), authoring (`test_suites`, `test_cases`, `test_steps`), execution (`test_runs`, `test_results`, `artifacts`), API testing (`api_collections`, `api_saved_requests`, `api_request_history`), defects (`defects`, `defect_comments`, `defect_attachments`), AI (`ai_generation_jobs`), and reporting/auditing (`reports`, `activity_logs`).

### Q17. Why did you use UUID v4 primary keys instead of auto-increment integers (`ADR-007`)?
Sequential integers expose record counts and simplify IDOR/enumeration attacks (`/projects/1`, `/projects/2`). UUID v4 keys prevent trivial enumeration while remaining globally unique across backups and environments.

### Q18. How do your ORM models stay compatible with both PostgreSQL and SQLite?
By using SQLAlchemy 2 portable `Uuid(as_uuid=True)` and `JSON().with_variant(JSONB(), "postgresql")`. PostgreSQL gets native `UUID` and indexed `JSONB`, while fast automated tests and the zero-Docker demo run on async SQLite (`PRAGMA foreign_keys=ON`).

### Q19. Explain the role of Alembic and your 8 migrations.
Alembic versions database schema changes cleanly (`0001_initial_schema` → `0008_perf_indexes`). Each migration captures incremental changes (categories, API testing tables, step timeouts, 7-state defect upgrade, AI jobs table, PDF report format check, and 4 performance indexes), enabling reproducible upgrades across machines.

### Q20. Why did `seed_demo.py` use `Base.metadata.create_all` on SQLite instead of Alembic?
Migrations `0002–0007` use direct `op.create_check_constraint` calls valid on PostgreSQL, but SQLite does not support `ALTER TABLE ... ADD CONSTRAINT` outside copy-and-move batch mode. Rather than rewriting already-verified PostgreSQL migrations, `seed_demo.py` creates all 19 tables via SQLAlchemy metadata strictly when targeting SQLite demo DBs, while PostgreSQL uses Alembic `0001→0008`.

### Q21. How did you fix the N+1 query discovered during the performance audit (`PERF-001`)?
`TestSuiteRepository.list_by_project` previously executed 2 extra SQL queries per suite in a loop (`2N + 2` queries). Replacing the loop with **1 batched `GROUP BY` count query** plus **1 batched `IN (...)` latest-run query** reduced it to a constant **4 queries** regardless of suite count.

---

## Part 4: Authentication, Security & OWASP Defenses (Q22–Q30)

### Q22. Why did you choose Argon2id over bcrypt or SHA-256 for password hashing?
Fast hashes like SHA-256 allow billions of GPU guesses per second. Bcrypt truncates inputs at 72 bytes. **Argon2id** (RFC 9106, via `argon2-cffi`) is memory-hard, resists both GPU cracking and side-channel attacks, and is the OWASP-recommended modern standard.

### Q23. Why do you combine in-memory JWT access tokens with hashed `refresh_tokens` in an `HttpOnly` cookie (`ADR-010`)?
Storing JWT access tokens in `localStorage` exposes them to XSS theft, while pure stateless JWTs cannot be revoked immediately. TestFlow keeps short-lived access JWTs strictly in JS memory (verified for `type="access"`), stores opaque refresh tokens in an `HttpOnly`, `SameSite=Lax` cookie scoped to `/api/v1/auth`, and persists only their **SHA-256 hash** in PostgreSQL so logout or password change revokes sessions instantly.

### Q24. How do you prevent CSRF on the cookie-based refresh endpoint (`SEC-003`)?
Besides `SameSite=Lax` and explicit `Authorization: Bearer` headers on regular API calls, `POST /auth/refresh` runs `_verify_cookie_csrf_origin`, returning `403 Forbidden` if a cross-origin `Origin` header is not in `CORS_ORIGINS`.

### Q25. How is Server-Side Request Forgery (SSRF) mitigated?
`URLGuard` enforces `http`/`https` only (blocks `file://`, `ftp://`, `javascript:`, `chrome://`), blocks cloud metadata hosts (`169.254.169.254`, `metadata.google.internal`), and blocks loopback/RFC1918 private IPs when `ALLOW_LOCAL_TARGETS=false`. `http_runner.py` disables redirects (`follow_redirects=False`) and env proxies (`trust_env=False`). Playwright enforces a route-level `page.route("**/*", ...)` interceptor plus same-origin checks on `goto`.

### Q26. How do you prevent SQL Injection and XSS across the stack?
- **SQLi:** 100% parameterized SQLAlchemy 2 ORM queries; `0` raw `f"SELECT"` sinks. Fuzz payloads (`' OR '1'='1`, `'; DROP TABLE projects; --`) return safely without `500`.
- **XSS & Markup Injection:** React auto-escapes JSX, `0` `dangerouslySetInnerHTML`/`eval()` calls exist, CSV exports neutralize formula prefixes (`=`, `+`, `-`, `@`), and ReportLab PDF `Paragraph(...)` calls XML-escape all dynamic strings (`_pdf_text`, `SEC-001`).

### Q27. How are uploaded defect screenshots secured?
`defect_service.py` enforces an allowlist (`image/png`, `image/jpeg`, `image/webp`), checks **binary magic-byte signatures** (rejecting renamed scripts/text files), caps size at **`5 MiB`**, renames stored files to random UUIDs, and verifies `path.is_relative_to(storage_root)` on downloads to block path traversal (`../../`).

### Q28. How do you prevent secrets from leaking in logs, history, or the frontend?
`GEMINI_API_KEY` stays strictly on the backend; `.env` and `.env.production` are gitignored; `api_testing` strips raw Bearer/API-key values before saving requests or history; `password_hash` is never returned; `RedactingFilter` masks `authorization`, `password`, `secret`, `api_key`, and `token` patterns in both text and JSON logs.

### Q29. What happens if someone deploys TestFlow with `APP_ENV=production` and a weak `SECRET_KEY` (`SEC-004`)?
FastAPI's `lifespan` hook raises `RuntimeError("SECRET_KEY must be a strong 32+ char secret in production.")` and refuses to boot, failing fast instead of signing JWTs with a default placeholder key.

### Q30. What rate limits are active across TestFlow (`SEC-002`, `SEC-005`)?
Sliding-window in-process rate limiters throttle **AI generation (`10 req / 60s` per user)**, **Auth login/register (`30 req / 60s` per IP)**, and **API execute (`60 req / 60s` per user)**. Exceeded requests return HTTP `429` with an RFC `Retry-After` header.

---

## Part 5: Automated Execution Engine (Playwright & API Testing) (Q31–Q37)

### Q31. Why doesn't TestFlow allow users to submit custom Python or shell scripts?
Executing arbitrary user-supplied Python or shell commands on the server causes immediate Remote Code Execution (RCE) risk. Instead, TestFlow enforces **allowlisted declarative steps** (`13` web actions and `5` HTTP methods/assertions) validated via Pydantic before execution (`ADR-011`).

### Q32. List the 13 validated low-code web automation actions supported by `web_actions.py`.
`goto`, `click`, `fill`, `select`, `check`, `uncheck`, `press`, `wait_for`, `assert_text`, `assert_title`, `assert_visible`, `assert_url`, and `screenshot`.

### Q33. How does `PlaywrightWebExecutor` isolate browser tests from each other?
Every test case executes inside a fresh, ephemeral Chromium `BrowserContext` (`accept_downloads=False`, `service_workers="block"`) with no shared cookies, local storage, or cache, and tears down cleanly inside a `finally` block using `contextlib.suppress`.

### Q34. How do long-running Playwright tests avoid blocking FastAPI HTTP requests?
`POST /projects/{id}/runs` inserts a `TestRun` row (`status="queued"`), schedules execution asynchronously via `asyncio.create_task(...)` (`ADR-009`), and returns **`202 Accepted`** immediately. The frontend polls `GET /runs/{id}` every `1.0–1.5 s` only while a run is `queued` or `running`.

### Q35. How does test cancellation work?
Cancellation is **cooperative**: `POST /runs/{id}/cancel` sets an in-memory `asyncio.Event` in `_CANCEL_EVENTS`, checked between test cases and between web automation steps so the executor stops cleanly and closes Playwright contexts without orphaned browsers.

### Q36. What is `backend/demo_target/app.py`, and why did you build it?
It is a controlled, self-owned FastAPI sample app (`/health`, `/login`, `/playground`, `/playground/summary`, `/api/items` CRUD, `/api/fail`, `/api/slow`, `/api/secure-bearer`, `/api/secure-apikey`, `/api/large`) ensuring automated system tests and live viva demos stay deterministic without depending on unstable third-party websites or unauthorized targets.

### Q37. What happens if an API response exceeds `1 MiB`?
`http_runner.py` caps the buffered response body at **`1 MiB`**, marks `response_truncated=True`, and records the original size—protecting backend RAM and PostgreSQL storage from giant payload DoS responses (verified against `demo_target /api/large`, which returns `1.2 MiB`).

---

## Part 6: Defect Tracking, AI Module & Reports/Analytics (Q38–Q43)

### Q38. Describe TestFlow's defect lifecycle and how invalid transitions are blocked.
The lifecycle is `new → open → in_progress → resolved → retest → closed` (with `reopened` allowed when retesting fails or a resolved/closed bug regresses). Every transition passes through `DefectStateMachine`, which rejects illegal jumps with HTTP **`409 Conflict`**. All `7 × 7 = 49` pairs are exhaustively verified by unit tests.

### Q39. How does automatic defect generation from a failed test result protect human control?
It uses a **two-step user-confirmed workflow**: `GET /results/{id}/defect-draft` returns a read-only prefilled draft (title, repro steps, expected vs actual, linked run/case) without writing to the DB; only after the user reviews/edits and confirms does `POST /results/{id}/create-defect` persist the defect and copy failure screenshots.

### Q40. How does the Gemini AI Test Case Generator work safely (`ai_adapter.py`)?
It calls the current official `google-genai` SDK (`client.interactions.create`, default model `gemini-4-hydrogen`) with **`store=False`**, wraps user input in prompt-injection delimiters, requires a strict JSON Schema `response_format`, validates every returned field via Pydantic (rejecting malformed AI output with `502`), never auto-executes AI output, and saves human-approved items strictly as `source="ai_generated"`, `type="manual"`, `status="draft"`.

### Q41. What happens when `GEMINI_API_KEY` is missing or Gemini is unavailable?
`GET /ai/status` and `/health/ready` honestly report `not_configured`, `AiTestGeneratorPage` displays an amber fallback banner linking to manual test creation, and generation calls return clean HTTP `503` (or `429`/`502`). All non-AI TestFlow features remain 100% functional.

### Q42. Why does the Analytics page display `Unavailable` for Requirements Coverage?
Because TestFlow does not have a dedicated requirements-to-test-case mapping table linked in the database. Rather than fabricating a fake percentage, the API explicitly returns `requirements_coverage: { available: false, percentage: null }` and the UI displays an honest `Unavailable` badge.

### Q43. How are PDF reports generated, and why did `SEC-001` matter?
Reports are generated server-side with **ReportLab** (`reportlab==5.1.3`) as A4 PDFs persisted as metadata/summary snapshots in `reports`. Previously, untrusted test titles containing `<`, `>`, or `&` were interpolated straight into ReportLab XML `Paragraph(...)` markup, which could break rendering (`500`). `_pdf_text` now XML-escapes every dynamic value (`SEC-001`).

---

## Part 7: Testing, Performance, Deployment & Limitations (Q44–Q50)

### Q44. Which formal black-box and white-box test design techniques did you apply?
- **Equivalence Partitioning (EP):** password validity, auth schemes, upload MIME types, AI output classes.
- **Boundary Value Analysis (BVA):** password lengths (`3`, `7`, `8`), `page_size` (`0`, `1`, `100`, `101`), `timeout_ms` (`499`, `500`, `30000`, `30001`), AI `max_cases` (`0`, `13`).
- **Decision Table Testing:** Exhaustive `7 × 7 = 49`-pair `DefectStateMachine` matrix.
- **White-Box Testing:** `pytest-cov` statement coverage, static sink scan, route-guard interceptor verification, and header-forwarding inspection.

### Q45. What are your exact verified code coverage and test counts?
- Backend: **`43/43` Pytest passed** with **`71.9%` statement coverage (`3,153 / 4,388` statements)**; `0` Ruff errors; `0` mypy errors across `73` files.
- Frontend: **`6/6` Vitest passed**; `0` ESLint/TypeScript errors; `0` production npm vulnerabilities (`47` packages).
- Frontend JS coverage is honestly **not measured** because `@vitest/coverage-v8` is not installed locally.

### Q46. What performance optimization made the biggest impact on the frontend?
Converting all 16 route pages in `frontend/src/App.tsx` to **`React.lazy()` + `<Suspense>`** (`PERF-003`) dropped the initial JS entry chunk by **67.0%**: from **`940.99 kB`** (`265.74 kB` gzip) down to **`310.65 kB`** (`96.16 kB` gzip), eliminated Rollup chunk warnings, and cut desktop max route load by **19.5%** (`305.6 ms → 246.1 ms`).

### Q47. What were your measured backend endpoint latencies?
Measured across 15 requests each (in-process ASGI + SQLite, target `≤ 300 ms` p95): `health/live` p50 `0.73 ms` / p95 `0.96 ms`, `projects` p50 `3.79 ms` / p95 `5.44 ms`, `suites` p50 `5.57 ms` / p95 `6.67 ms`, and `analytics/summary` p50 `5.89 ms` / p95 `9.22 ms`. Real PostgreSQL TCP round-trips add ~1–5 ms per query locally.

### Q48. What real bug did your clean-install smoke test catch before final delivery?
Three real bugs: (1) `backup.ps1` / `restore.ps1` sliced relative paths with `Substring` instead of resolving `(Resolve-Path ...).Path`; (2) Pydantic `EmailStr` rejected `@testflow.local` (RFC 6762 reserved mDNS TLD), fixed by switching to `@demo.testflow.org`; and (3) Alembic SQLite `ALTER` limitations, handled cleanly by `_ensure_sqlite_schema()` in `seed_demo.py`.

### Q49. Why is `UVICORN_WORKERS=1` explicitly pinned in Docker production config?
Because TestFlow's async execution orchestrator (`asyncio.create_task` + `_CANCEL_EVENTS`) and sliding-window rate limiters live in process memory (`ADR-009`, `ADR-011`). Running multiple Uvicorn workers would split cancellation events and multiply rate limits until state is externalized to Redis or Celery.

### Q50. What are the top three improvements you would prioritize next?
1. Externalize background test runs and rate limiters to **Redis + Celery (or PostgreSQL `SKIP LOCKED`)** for multi-worker horizontal scaling and crash durability.
2. Add **Firefox & WebKit** Playwright browser engines and **read-only `Viewer` RBAC** (`QA-BUG-006`).
3. Install **Git, Docker Desktop, PostgreSQL 16, `pip-audit`, and `@vitest/coverage-v8`** in GitHub Actions CI to run live PostgreSQL `EXPLAIN ANALYZE`, container builds, and full backend + frontend CVE/coverage gates automatically on every commit.

