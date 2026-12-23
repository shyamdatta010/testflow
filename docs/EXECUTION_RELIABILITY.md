# Execution Engine Reliability Audit & Recovery Design — TestFlow

**Last Updated:** 2026-12-23 (`0013_run_reliability`)  
**Decision Record:** `ADR-013` in [DECISIONS.md](DECISIONS.md)

---

## 1. Failure Mode Audit Matrix

| Failure Scenario | Previous Behavior | Implemented Hardening (`0013_run_reliability`) |
| :--- | :--- | :--- |
| **Backend restarts during execution** | In-flight `asyncio.create_task` dropped; `test_runs` row stuck permanently in `queued` or `running` | FastAPI lifespan calls `recover_interrupted_runs()` on startup, marking stale rows **`interrupted`** with `finished_at` + `error_message`, preserving partial results, and emitting terminal `run.interrupted` SSE event. |
| **Database connection fails mid-run** | Unhandled `SQLAlchemyError` could leave dirty session or leaked `_CANCEL_EVENTS[run_id]` | `_safe_commit()` rolls back cleanly; outer `except` attempts honest `interrupted` persistence and `finally:` always pops `_CANCEL_EVENTS[run_id]`. |
| **Browser process crashes** | Unhandled Playwright exception aborted entire batch run | `_execute_with_retries()` catches unexpected executor crashes, retries up to `max_retries` (`0..3`) within remaining run timeout budget, and marks exhausted failures **`error`** (never `passed`). |
| **API request times out** | Already bounded by HTTPX timeout + `asyncio.timeout(remaining)` | Kept intact; timeout produces explicit `error` outcome and SSE `run.failure` alert. |
| **User cancels a running test** | Cooperative `_CANCEL_EVENTS` only; cancelling `queued` run didn't emit SSE terminal event | Cooperative cancel stops between cases/steps, persists `cancelled`, immediately emits `run.cancelled` SSE event even for `queued` runs, and cleans up `_CANCEL_EVENTS`. |
| **Duplicate execution requests** | Two identical `POST /projects/{id}/runs` spawned two duplicate runs | Optional `Idempotency-Key` header or `idempotency_key` body field backed by `UNIQUE(project_id, idempotency_key)` returns the existing `TestRun` without spawning duplicates. |
| **Scheduled execution overlaps another run** | Addressed in `FR-026` | `asyncio.Lock` + `active_run_lock_at` + `allow_overlap=False` check prevents overlapping triggers (`skipped_overlap` logged). |

---

## 2. Resource Limits & Concurrency Controls

- **Bounded run concurrency:** `MAX_CONCURRENT_RUNS=2` (`asyncio.Semaphore` per event loop) prevents burst requests from exhausting RAM/CPU with simultaneous Playwright browsers.
- **Heartbeat tracking:** `test_runs.worker_heartbeat_at` and `attempt_count` persist progress on start and after each test case commit.
- **Graceful shutdown:** FastAPI lifespan calls `cancel_active_run_tasks(timeout_seconds=5.0)` before disposing the DB engine.
- **SQLite compatibility:** Full `batch_alter_table` migration in `0013_run_reliability.py` preserves zero-Docker SQLite demo compatibility.

---

## 3. PostgreSQL Durable Queue vs. Redis / Celery Evaluation

| Approach | Benefits | Costs / Complexity | Recommendation |
| :--- | :--- | :--- | :--- |
| **Current: Single-worker `asyncio` + DB recovery + `Idempotency-Key` + `Semaphore`** | Zero extra infrastructure; runs cleanly on Windows 11 SQLite & Docker PG16; restart recovery prevents stuck runs | Single-worker (`--workers 1`) only | **Selected for v1.x / University Release** |
| **PostgreSQL Durable Queue (`FOR UPDATE SKIP LOCKED`)** | Multi-worker safe, survives restarts automatically, zero new infra services (reuses PG16!) | Slightly more SQL polling logic; incompatible with SQLite locking (needs fallback) | **Recommended Next Upgrade** if multi-worker PG16 deployment is needed |
| **Redis + Celery / Microservices** | Industry-scale distributed routing, retries, beat scheduling, flower monitoring | Adds 2–3 extra containers (Redis, Celery Worker, Beat), Windows quirks, serialization overhead | **NOT recommended** for a 12-week university project unless horizontal multi-node scaling is required |

### Migration Path (If Multi-Worker Scaling Is Needed Later)
1. Add a PostgreSQL worker process polling `test_runs WHERE status = 'queued' FOR UPDATE SKIP LOCKED`.
2. Reuse `execute_run_job()` unchanged — only swap `_spawn_run_task()` for enqueue-only DB insert.
3. Keep SQLite single-worker fallback for zero-Docker local demos.
