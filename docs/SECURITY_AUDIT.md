# Security Audit Report — TestFlow

**Audit Date:** 2026-12-22  
**Scope:** Authorized local development environment (`frontend/`, `backend/`, `demo_target/`). No external or unauthorized targets were scanned.  
**Regression Verification:** `ruff check` (`0` errors), `mypy app` (`0` errors / 73 files), `pytest -v` (**`43/43 passed`**), `npm audit --omit=dev` (**`0` vulnerabilities / 47 prod packages**), `vitest` (**`6/6 passed`**).

---

## 1. Findings Summary (Prioritized by Severity)

| ID | Severity | Area | Finding | Status |
| :--- | :---: | :--- | :--- | :---: |
| `SEC-001` | **High** | PDF Markup Injection / DoS | `report_exporter.py` interpolated untrusted titles, names, and error messages directly into ReportLab XML `Paragraph(...)`, allowing `<script>` / `<img ...>` / malformed `<` or `&` to break PDF rendering (`500`). | **FIXED** (`_pdf_text` uses `xml.sax.saxutils.escape`) |
| `SEC-002` | **High** | Broken Auth / Rate Limiting | `/auth/login` and `/auth/register` lacked rate limiting, permitting automated credential stuffing and signup flooding. | **FIXED** (per-IP `SlidingWindowRateLimiter`: `30 req / 60s` + `429 Retry-After`) |
| `SEC-003` | **Medium** | CSRF Defense-in-Depth | Cookie-based `POST /auth/refresh` relied solely on `SameSite=Lax` without checking cross-origin `Origin` headers. | **FIXED** (`_verify_cookie_csrf_origin` returns `403` on untrusted `Origin`) |
| `SEC-004` | **Medium** | Secret Management | Default placeholder `SECRET_KEY` in `config.py` lacked a startup fail-fast guard for production deployments. | **FIXED** (`main.py` raises `RuntimeError` if `app_env=production` with weak/default key; warns in dev) |
| `SEC-005` | **Low** | Outbound Proxy Abuse | `POST /projects/{id}/api-testing/execute` had no per-user throttle. | **FIXED** (`60 req / 60s` per user + `429 Retry-After`) |
| `QA-BUG-001` | **High** | HTTP Security Headers / CORS | Added `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and explicit CORS methods/headers allowlists (prior QA pass). | **FIXED** |

---

## 2. Review Across All 12 Security Domains

| # | Domain | Assessment | Evidence & Controls |
| :---: | :--- | :---: | :--- |
| 1 | **SQL Injection** | **PASS** | 100% parameterized SQLAlchemy 2 ORM queries; `0` raw `f"SELECT"` / `text(f"...")` sinks. SQLi fuzz payload (`' OR '1'='1` and `'; DROP TABLE projects; --`) returns safely with no `500`. |
| 2 | **Cross-Site Scripting (XSS)** | **PASS** | React escapes rendered text by default; `0` `dangerouslySetInnerHTML` / `innerHTML` / `eval()` calls; CSV exports neutralize formula injection (`=`, `+`, `-`, `@`); **ReportLab PDF `Paragraph()` now XML-escaped (`SEC-001`)**. |
| 3 | **Cross-Site Request Forgery (CSRF)** | **PASS** | Refresh cookie uses `HttpOnly`, `SameSite=Lax`, scoped `path="/api/v1/auth"`, configurable `COOKIE_SECURE`, **plus explicit `Origin` header validation (`SEC-003`)**. API calls use explicit `Authorization: Bearer` headers (not cookies). |
| 4 | **Broken Authentication** | **PASS** | Argon2id password hashing (`argon2-cffi`), short-lived HS256 JWT access tokens with `type="access"` check, opaque SHA-256-hashed refresh tokens with rotation & logout revocation, password change revokes all active refresh tokens, generic `401` on invalid credentials, **rate-limited login/register (`SEC-002`)**. |
| 5 | **Broken Access Control** | **PASS** | 4-role RBAC (`admin`, `tester`, `developer`, read-only `viewer`) enforced at both global and project-membership levels via `ensure_project_write_access` (`0011_viewer_role`). Cross-user & cross-project `403` verified across all modules incl. `/analytics/summary?project_id=`, API Testing credentials, AI jobs, manual execution, defects, and reports (`QA-BUG-006` **CLOSED**). |
| 6 | **Server-Side Request Forgery (SSRF)** | **PASS** | `URLGuard` blocks non-HTTP(S) schemes (`file://`, `ftp://`, `javascript:`), cloud metadata hosts (`169.254.169.254`, `metadata.google.internal`), and loopback/RFC1918 private IPs when `ALLOW_LOCAL_TARGETS=false`. `http_runner.py` sets `follow_redirects=False` and `trust_env=False`. Playwright enforces `page.route("**/*", ...)` + authorized same-origin check on `goto`. |
| 7 | **Insecure File Uploads** | **PASS** | Defect screenshot uploads allow only `image/png`, `image/jpeg`, `image/webp`, verify **magic-byte signatures**, enforce **`5 MiB` cap**, store random UUID filenames, and verify `is_relative_to(storage_root)` on downloads. |
| 8 | **Exposed Credentials** | **PASS** | `0` hardcoded API keys/tokens across `backend/app/` and `frontend/src/`. `GEMINI_API_KEY` stays strictly server-side; `.env` is gitignored; `api_testing` strips raw Bearer/API-key secrets before persisting saved requests or history. |
| 9 | **Sensitive Data Leakage** | **PASS** | `RedactingFilter` masks credential-like log pairs; `response_headers` sanitize auth headers; `password_hash` never returned; `store=False` passed to Gemini Interactions API; unified error handler hides stack traces. |
| 10 | **Insecure Automated Test Execution** | **PASS** | Zero `eval()`, `exec()`, `subprocess`, or shell command execution. Strict allowlists (`ALLOWED_WEB_ACTIONS`, `ALLOWED_HTTP_METHODS`), isolated Chromium `BrowserContext` (`accept_downloads=False`, `service_workers="block"`), timeouts (`1–30s` step, `5–120s` run), `1 MiB` API response cap, and AI drafts always saved as `manual` `draft` records. |
| 11 | **Dependency Vulnerabilities** | **PASS (Frontend) / Partial (Backend)** | `npm audit --omit=dev --json` returned **`0` vulnerabilities** (`0` critical/high/moderate/low across `47` prod packages). Python packages are current 2026 releases (`fastapi 0.168.4`, `cryptography 51.0.1`, `sqlalchemy 2.1.10`, `google-genai 3.12.0`); `pip-audit` is not installed locally. |
| 12 | **Insufficient Rate Limiting** | **PASS (In-Process)** | Sliding-window rate limits active on **AI generation (`10/60s`)**, **Auth login/register (`30/60s`)**, and **API execute (`60/60s`)**, all returning `429` + RFC `Retry-After` header. |

---

## 3. Remaining Security Risks & Mitigations

1. **In-process rate limiter resets on restart / non-shared across workers:** For multi-worker production deployment, back rate limiting with Redis or an API gateway.
2. **`COOKIE_SECURE` defaults to `False` for local HTTP dev:** Must be set to `COOKIE_SECURE=true` behind HTTPS/TLS in production.
3. **DNS rebinding window on `URLGuard`:** Resolving a hostname before `httpx` connects leaves a brief TOCTOU window in adversarial internet deployments; mitigate via egress firewalling in production.
4. **No Python CVE scanner (`pip-audit`) installed locally:** Add `pip-audit` to GitHub Actions CI once Git/GitHub is configured.
5. **Development `SECRET_KEY` fallback:** Guarded in `production` mode (`SEC-004`), but ensure `.env` sets a strong random 32+ char key on every deployed host.
6. *(Closed 2026-12-23)* **`QA-BUG-006` resolved:** Read-only `viewer` role implemented across DB (`0011_viewer_role`), backend (`ensure_project_write_access`), frontend (`ForbiddenState` & read-only controls), demo seed, and automated tests (`51/51` backend, `19/19` frontend, `10/10` Playwright E2E).

---

## 4. `v1.0.0` Deployment & Public Repository Verification Update (2026-12-22)

- **Production OpenAPI Docs Disabled:** `backend/app/main.py` disables `/docs`, `/redoc`, and `/openapi.json` (`404`) when `APP_ENV=production` and `APP_DEBUG=false` (verified in live production smoke test).
- **Non-Root Container Hardening:** `backend/Dockerfile` executes as unprivileged user `testflow`; `docker-compose.prod.yml` binds PostgreSQL strictly to `127.0.0.1:5432` and applies memory limits and JSON log rotation.
- **Nginx Reverse Proxy Headers:** `frontend/nginx.conf` mirrors `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and enforces `client_max_body_size 6m`.
- **Enhanced Logging Redaction:** `backend/app/core/logging.py` supports structured JSON logs (`LOG_FORMAT=json`), rotating files (`5 MiB × 5`), and redacts credential-like patterns in both `record.msg` and formatted `record.args` / exception tracebacks.
- **Demo Account Email Standard:** Updated `seed_demo.py` from RFC 6762 `.local` to `@demo.testflow.org` so Pydantic `EmailStr` validation stays strict without bypassing RFC rules.
- **Public GitHub Secret Scan:** Repository `shyamdatta010/testflow` (`main`, public) verified clean prior to upload and publication — **`0` secret hits** across all `244` tracked files, `.env`/`.env.production`/`backups/`/`backend/logs/`/`*.db` excluded via `.gitignore`.
- **GitHub Actions CI:** Run [`51119600079`](https://github.com/shyamdatta010/testflow/actions/runs/51119600079) (`74f7add`) passed both Backend and Frontend checks on `ubuntu-latest`.
