# Architecture Decision Records (ADRs) — TestFlow

This document records significant technical decisions, alternatives considered, and rationale to support maintainability and **university viva defense**.

---

## ADR-001: Modular Monolith Over Microservices
- **Status:** Accepted (2026-12-22)
- **Context:** 12-week university project developed on Windows 11 with a single repository and limited operational complexity budget.
- **Decision:** Build FastAPI as a **layered modular monolith** (`api` -> `services` -> `repositories` -> `models`) with a separate React SPA frontend.
- **Alternatives Considered:** Microservices (separate Auth, Runner, Defect, AI services). Rejected due to inter-service networking, distributed tracing, and deployment overhead disproportionate to a 12-week student timeline.
- **Consequences (Viva Point):** Retains clean module boundaries and SOLID separation so individual subsystems (like the Playwright runner) can be extracted to a standalone worker later without rewriting domain logic.

## ADR-002: FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL
- **Status:** Accepted (2026-12-22)
- **Context:** Project requires Python backend, PostgreSQL, strong API documentation, and Playwright/Gemini Python SDK compatibility.
- **Decision:** Use FastAPI with Pydantic v2 DTOs, SQLAlchemy 2 async ORM, and Alembic versioned migrations.
- **Alternatives Considered:** Django REST Framework (heavier monolith conventions, slower async Playwright integration) and Flask (requires manually assembling validation, async, and OpenAPI docs).
- **Consequences (Viva Point):** Automatic OpenAPI/Swagger docs, native async I/O for HTTPX/Playwright, strict runtime validation via Pydantic, and reproducible schema evolution via Alembic.

## ADR-003: Strategy Pattern for Automated Test Executors
- **Status:** Accepted (2026-12-22)
- **Context:** TestFlow must execute both API tests (`httpx`) and browser/web tests (`Playwright`), and should stay extensible for future test types.
- **Decision:** Define a common `TestExecutor` interface implemented by `ApiTestExecutor` and `PlaywrightWebExecutor`.
- **Consequences (Viva Point):** Directly demonstrates the **Open/Closed Principle** — new runners can be added without altering the test run orchestrator.

## ADR-004: Dependency Inversion for Gemini AI Integration (`google-genai`)
- **Status:** Accepted (2026-12-22)
- **Context:** AI-assisted test generation must use the Gemini API securely without coupling domain tests to live network calls or API quotas.
- **Decision:** Define an `AITestGenerator` protocol; implement `GeminiTestGenerator` using the current official `google-genai` SDK (`client.interactions.create(...)` with structured JSON output schema) and read `GEMINI_MODEL` and `GEMINI_API_KEY` from `.env`.
- **Consequences (Viva Point):** Unit tests stay fast and deterministic using a stubbed adapter, the model can be upgraded via `.env` without code changes, and API keys never reach the frontend. Human-in-the-loop review prevents unverified AI outputs from polluting test suites.

## ADR-005: Target URL Validation Guard (`url_guard.py`)
- **Status:** Accepted (2026-12-22)
- **Context:** An automated test runner issues HTTP requests and launches headless browsers toward user-supplied URLs — a classic Server-Side Request Forgery (SSRF) risk surface.
- **Decision:** Validate every target URL against `http`/`https` schemes, project host allowlists, timeouts, and an explicit `ALLOW_LOCAL_TARGETS` environment flag before execution.
- **Consequences (Viva Point):** Demonstrates security-by-design while still letting students safely test local demo apps on `localhost` when explicitly enabled.

## ADR-006: Zero Hardcoded Production Data (Optional CLI Seed Only)
- **Status:** Accepted (2026-12-22)
- **Context:** Project constraint explicitly forbids hardcoded data in completed production features.
- **Decision:** All frontend dashboards, tables, charts, and API responses read strictly from PostgreSQL. For local demos/viva rehearsals, an explicit standalone CLI script (`python -m app.scripts.seed_demo`) may populate clearly labeled sample records.
- **Consequences (Viva Point):** Guarantees authentic database-backed behavior and honest empty/error states during evaluation.

## ADR-007: Argon2 Password Hashing & UUID Primary Keys
- **Status:** Accepted (2026-12-22)
- **Context:** Authentication and multi-project resources need strong baseline security using open-source libraries.
- **Decision:** Hash passwords with Argon2 (`argon2-cffi`) and use UUID v4 primary keys across domain tables.
- **Alternatives Considered:** Bcrypt (older, 72-byte input cap) and integer auto-increment IDs (vulnerable to sequential ID enumeration).
- **Consequences (Viva Point):** Argon2 is the modern memory-hard password hashing standard recommended by OWASP, and UUIDs reduce Enumeration/IDOR exposure.

## ADR-008: Unidirectional Module Dependency Rules & 4 Trust Boundaries
- **Status:** Accepted (2026-12-22)
- **Context:** Modular monoliths decay into "big balls of mud" if routers query ORM tables directly or SDK imports leak everywhere.
- **Decision:** Enforce the allowed dependency matrix in `docs/ARCHITECTURE.md` (`api → services → repositories → models`; third-party SDKs quarantined behind interfaces) and explicit trust boundaries (`B1` Client–API, `B2` API–DB/Artifacts, `B3` Runner–SUT, `B4` AI–Gemini).
- **Consequences (Viva Point):** High cohesion and low coupling keep unit tests fast, upgrades localized, and security reviews straightforward.

## ADR-009: In-Process Async Run Orchestrator Over Redis/Celery
- **Status:** Accepted (2026-12-22)
- **Context:** Automated test runs must return `202 Accepted` immediately without blocking FastAPI request handlers, while keeping infrastructure simple for Windows 11 local development.
- **Decision:** Use an in-process async background orchestrator inside `TestRunService` with database-persisted state (`queued` → `running` → `completed`/`failed`/`cancelled`) rather than introducing Redis + Celery + Beat containers.
- **Alternatives Considered:** Celery + Redis broker. Rejected as premature operational overhead for single-host academic deployment.
- **Consequences (Viva Point):** Zero extra broker infrastructure to run/debug on Windows 11, and cleanly swappable later if multi-node horizontal scaling is ever required.

## ADR-010: Hashed Refresh Token Table, Role Escalation Guard & Portable ORM Types
- **Status:** Accepted (2026-12-22)
- **Context:** Stateless JWTs alone cannot be revoked immediately on logout or password change; public registration must prevent privilege escalation; and local CI runs before PostgreSQL is installed.
- **Decision:**
  - Store SHA-256 digests of opaque refresh tokens in `refresh_tokens` and rotate on every `/auth/refresh` call (instant server-side revocation on logout and password change).
  - Restrict global roles to `admin`, `tester`, `developer`, and read-only `viewer` (updated by `0011_viewer_role`); disallow self-registering as `admin` (`422` validation error).
  - Use SQLAlchemy 2 portable `Uuid(as_uuid=True)` and `JSON().with_variant(JSONB(), "postgresql")` so PostgreSQL uses native `UUID`/`JSONB` while integration tests execute cleanly on in-memory async SQLite with `PRAGMA foreign_keys=ON`.
## ADR-011: Allowlisted Declarative Execution, Isolated Playwright Contexts & Known Limitations
- **Status:** Accepted (2026-12-22)
- **Context:** Running automated browser and HTTP tests creates severe security surfaces (arbitrary code execution, SSRF, cookie/session bleed between tests, memory leaks, runaway processes).
- **Decision:**
  - Strictly forbid arbitrary Python or shell execution on the host. `PlaywrightWebExecutor` allows only 13 predefined actions (`goto`, `click`, `fill`, `select`, `check`, `uncheck`, `press`, `wait_for`, `assert_text`, `assert_title`, `assert_visible`, `assert_url`, `screenshot`) and `ApiTestExecutor` allows only declarative HTTP methods + validated assertions.
  - Run every web test in a fresh, isolated Chromium `BrowserContext` disposed in `finally`.
  - Enforce `URLGuard` (blocks `file://`, cloud metadata hosts `169.254.169.254`, private/loopback IPs unless `ALLOW_LOCAL_TARGETS=true`).
  - Cap batch size (`50` cases), artifact size (`2 MiB`), step timeout (`30 s`), and run timeout (`120 s`).
- **Known Limitations (Honest Viva Notes):**
  - Background tasks run via in-process `asyncio.create_task` + in-memory `_CANCEL_EVENTS`: restarting FastAPI mid-run drops in-flight tasks (mitigated later by upgrading to a durable worker queue such as Redis/Celery or Postgres `SKIP LOCKED` polling).
  - Concurrent Playwright browsers run sequentially per run on a single host to stay memory-safe on Windows 11 laptops.
  - Cancellation is cooperative (checked between test cases and web steps).

## ADR-012: Sequential Playwright browser profiles

Use one run with independent results per case and engine. Preserve single execution for manual and API cases, the shared resource limits and the existing JSON result schema. Validate availability before scheduling and preserve engine identity on retry. Use viewport dimensions for consistent responsive checks across all three engines. Physical device emulation is outside this decision.

## ADR-013: Hardened Single-Worker Execution Reliability Over Redis/Celery (`0013_run_reliability`)
- **Status:** Accepted (2026-12-23)
- **Context:** Auditing `asyncio.create_task` revealed dropped in-flight tasks left `test_runs` stuck in `queued`/`running` after backend restarts, duplicate `POST /runs` requests could spawn duplicate runs, unbounded concurrent runs could exhaust RAM, and executor crashes aborted batches without transient retry.
- **Decision:** Keep the modular monolith single-worker (`UVICORN_WORKERS=1`) and harden it with: explicit `interrupted` status + startup `recover_interrupted_runs()`, `Idempotency-Key` uniqueness, `asyncio.Semaphore(MAX_CONCURRENT_RUNS=2)`, bounded crash retries (`max_retries` `0..3`), `worker_heartbeat_at`, DB rollback guards, and graceful shutdown cleanup — **without** adding Redis, Celery, or microservices.
- **Evaluation:** A PostgreSQL `FOR UPDATE SKIP LOCKED` durable queue is sufficient for future multi-worker scaling without extra broker containers. Full benefits/costs/migration plan documented in [EXECUTION_RELIABILITY.md](EXECUTION_RELIABILITY.md).

## ADR-014: 6-Job Free-Tier GitHub Actions CI, Draft Tag Releases & Lazy Nginx DNS
- **Status:** Accepted (2026-12-23)
- **Context:** Initial 2-job CI did not verify PostgreSQL 16 migrations, Playwright E2E against the built SPA, dependency audits, or Docker builds, and `nginx.conf` failed standalone `nginx -t` due to eager upstream DNS resolution of `backend`.
- **Decision:**
  - Expand `.github/workflows/ci.yml` to 6 jobs (`backend`, `postgres-migrations`, `frontend`, `e2e-smoke`, `security-audit`, `docker-build`) under minimal `contents: read` permissions, frozen lockfiles, caching, and artifact uploads (100% free GitHub-hosted runners).
  - Add `.github/workflows/release.yml` triggered on `v*` SemVer tags to build archives, `SHA256SUMS.txt`, and **draft** GitHub Releases requiring explicit manual maintainer approval to publish (zero automatic public deployment).
  - Configure `resolver 127.0.0.11 valid=30s ipv6=off;` + variable `proxy_pass` in `frontend/nginx.conf` so `nginx -t` succeeds standalone and container restarts never wedge Nginx.
- **Consequences (Viva Point):** Real PostgreSQL 16 migrations (`0001→0013`, downgrade round-trip, `26` tables, `99` indexes) and Docker builds are now continuously verified on every push/PR even before WSL 2 is enabled locally.
