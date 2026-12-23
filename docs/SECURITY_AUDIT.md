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

---

## 5. Second Independent Security Audit — Post Cycle 2 (`2026-12-23`)

**Scope:** Re-audit after adding Requirements/RTM (`0009`), Manual Execution (`0010`), Read-Only `Viewer` RBAC (`0011`), JSON/CSV Exchange (`FR-016`), Gemini AI `v1.5.0`, Cross-Browser Playwright (`Chromium`/`Firefox`/`WebKit`), Scheduled Runs (`0012`), SSE Monitoring (`FR-043`), and Execution Reliability (`0013`).  
**Important Caveat:** *Passing automated tests, static checks, and dependency audits does **not** guarantee the application is production-secure. Public deployment requires TLS termination, egress firewalling, externalized secrets, Redis-backed rate limiting, and independent penetration testing.*

### 5.1 New Findings — Confirmed vs. Theoretical / Residual

| ID | Severity | Type | Finding | Status |
| :--- | :---: | :---: | :--- | :---: |
| `SEC-201` | **High** | Confirmed | `URLGuard` only checked `BLOCKED_METADATA_HOSTS` by exact hostname, allowing IPv4-mapped IPv6 (`[::ffff:169.254.169.254]`), `169.254.170.2`, `fd00:ec2::254`, or DNS resolving to metadata IPs when `ALLOW_LOCAL_TARGETS=true`. DNS resolution errors also failed open instead of failing closed. | **FIXED** (`url_guard.py`: `_unwrap_ip`, `_METADATA_NETWORKS` always blocked even locally, `is_multicast`/`is_unspecified`/`is_reserved`, fail-closed DNS) |
| `SEC-202` | **High** | Confirmed | `_verify_cookie_csrf_origin()` only checked `Origin` (bypassable when `Origin` was stripped and only cross-origin `Referer` was sent), and `main.py` did not warn on `COOKIE_SECURE=false` or `ALLOW_LOCAL_TARGETS=true` in `production`. | **FIXED** (`auth.py`: added `Referer` origin check; `main.py`: explicit production startup warnings) |
| `SEC-203` | **Medium–High** | Confirmed | `docker-compose.yml` set `FORWARDED_ALLOW_IPS: "*"`, letting direct callers spoof `X-Forwarded-For` to bypass per-IP auth rate limits; `docker-compose.prod.yml` lacked `no-new-privileges:true` / `cap_drop: ["ALL"]`. | **FIXED** (`FORWARDED_ALLOW_IPS: ${FORWARDED_ALLOW_IPS:-127.0.0.1}`, `no-new-privileges:true` on all services, `cap_drop: ["ALL"]` on `backend`) |
| `SEC-204` | **Medium** | Confirmed | `http_runner.py` interpolated raw `httpx.HTTPError` / timeout URL strings into `error_message` without credential scrubbing. | **FIXED** (`scrub_sensitive_text()` applied to error & timeout messages) |
| `SEC-205` | **Low–Med** | Theoretical / Residual | DNS-rebinding TOCTOU window between `URLGuard.validate()` and `httpx`/`Playwright` socket connect cannot be eliminated purely in Python without breaking SNI/browser stacks. | **MITIGATED / DOCUMENTED** (requires container/VPC egress firewalling in prod) |
| `SEC-206` | **Info / Low** | Dependency | `pip-audit 2.10.1`: `pillow 13.0.0` (`CVE-2026-137940`, no PyPI fix yet) — ImageMath `INT32_MIN / -1` on crafted TIFF. Unreachable: `ImageMath` unused and uploads reject TIFF via PNG/JPEG/WebP magic bytes. | **ACCEPTED / WATCHING** |
| `SEC-207` | **Medium (Dev-Only)** | Dependency | `npm audit --json`: **`0` prod vulnerabilities** (`47` prod deps), **`12` devDependency-only vulnerabilities** (`4` crit, `2` high, `6` mod) inside `vitest 2.1.9` / nested `vite <= 6.4.5` (requires semver-major upgrade to `vitest@5.x`). Not shipped in `frontend/dist/`. | **OPEN (Dev-Only)** — upgrade `vitest` major in dedicated PR; never expose dev server publicly |

### 5.2 Public GitHub Commit History Secret Scan (`2026-12-23`)
- Scanned reachable Git commits (`git log --all -p`, up to `200` commits) and `git ls-files` for tracked `.env`, `.pem`, `.key`, `.db`, `.sqlite`, and credential patterns (`AIza...`, `sk-...`, `ghp_...`, `github_pat_...`, `AKIA...`, PEM keys, JWT literals).
- **Tracked risky files:** `[]` (`0` files).
- **Pattern hits (secret values never printed):** `3` intentional fake unit-test fixtures only:
  - `backend/tests/test_sse_monitoring.py` (`342edb8d3d`) — synthetic redaction-test strings
  - `backend/tests/test_ai_generator.py` (`c9205671e4`) — synthetic key-scrubbing test string
- **Real secrets discovered:** **`0`** — no rotation required.

### 5.3 Dependency Audit Evidence (`2026-12-23`, Live Online Scans)
- **Python (`pip-audit 2.10.1`):** `1` advisory (`pillow 13.0.0`, `CVE-2026-137940`, `fix_versions: []`, unreachable).
- **JavaScript (`npm audit --omit=dev`):** **`0` vulnerabilities** across `47` production packages.
- **JavaScript (`npm audit` incl. devDeps):** `12` dev-only advisories nested in `vitest 2.1.9` (see `SEC-207`).

### 5.4 Static Sink & Controls Re-Verification
- Re-verified across `backend/app/` and `frontend/src/`: `0` `eval`/`exec`/`subprocess`/`os.system`/`pickle`/`yaml.load`/`dangerouslySetInnerHTML`/`innerHTML`/`md5`/`sha1` sinks.
- Confirmed CSV exports neutralize formula injection (`=`, `+`, `-`, `@`, `\t`, `\r`); JSON imports enforce `2 MiB` / `500` cases / `100` steps caps and recursive secret scrubbing; AI drafts always persist as `manual` `draft`; SSE streams use `Authorization` header (never query-string tokens) and scrub sensitive log patterns; `Viewer` RBAC returns `403` across all write/AI/API-testing endpoints.
- **Regression Suite:** [test_security_audit_v2.py](file:///C:/Users/shyam/.gemini/antigravity/scratch/testflow/backend/tests/test_security_audit_v2.py) added covering `SEC-201`, `SEC-202`, and `SEC-204`.
