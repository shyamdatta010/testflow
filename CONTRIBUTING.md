# Contributing to TestFlow

Thank you for contributing to **TestFlow — Automated Software Testing and Quality Assurance Platform**. This repository is an academic Software Engineering project maintained with strict engineering, security, and visual-design standards.

## Development Rules & Architecture

Before making changes, review:
- [AGENTS.md](AGENTS.md) — project operating rules and workflow checklist
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — modular monolith design (`backend/app/`, `frontend/src/`)
- [docs/GUI_GUIDELINES.md](docs/GUI_GUIDELINES.md) — **locked** dark monochrome visual identity
- [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md) — REST API and SSE contracts
- [docs/SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md) — security controls and known risks

Key principles:
1. **Preserve the locked GUI theme** — do not alter core colour tokens (`#09090B`, `#18181A`, `#28282A`, `#27272A`, `#FAFAFA`, `#A1A1AA`, `#71717A`, `#22A04F`, `#E9A119`, `#D02C2B`, `#2063EF`), sidebar identity, or typography without explicit approval.
2. **Modular monolith** — keep routes thin, business logic in `services/`, DB access in `repositories/`, and keep frontend API clients in `src/lib/`.
3. **Never commit secrets** — never commit `.env`, `.env.production`, API keys (`GEMINI_API_KEY`), JWT secrets, cookies, or database dumps.
4. **Database changes require Alembic migrations** — add a sequential reversible migration in `backend/alembic/versions/` and keep SQLite demo compatibility working.
5. **No fabricated results** — never hardcode mock data into production views or invent coverage/performance metrics.
6. **Zero paid services** — prefer free and open-source tools and local runners.

## Local Setup

### Prerequisites
- Python `3.12+` and `uv`
- Node.js `22+` and `npm 10+`
- Git for Windows (or Git on Linux/macOS)
- Optional: Docker Desktop + WSL 2 for PostgreSQL 16 verification

### Backend
```bash
cd backend
uv sync --frozen --dev
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run playwright install chromium firefox webkit
ALLOW_LOCAL_TARGETS=true uv run pytest --cov=app
```

### Frontend
```bash
cd frontend
npm ci
npm run lint
npm run format:check
npx tsc -b --noEmit
npx vitest run --coverage
npm run build
```

### Playwright E2E Smoke (Optional Locally)
```bash
# Terminal 1: seed and start backend on :8000 (use a throwaway local DB)
cd backend
DATABASE_URL=sqlite+aiosqlite:///./storage/e2e_local.db uv run python scripts/seed_demo.py
DATABASE_URL=sqlite+aiosqlite:///./storage/e2e_local.db ALLOW_LOCAL_TARGETS=true \
  uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1

# Terminal 2: preview built frontend on :5173
cd frontend
npx vite preview --host 127.0.0.1 --port 5173 --strictPort

# Terminal 3: run smoke spec
cd frontend
E2E_BASE_URL=http://127.0.0.1:5173 npm run test:e2e
```

## Branching & Commit Conventions

- Create a short-lived feature or fix branch from `main` (e.g. `feat/rtm-export`, `fix/modal-focus`, `docs/ci-guide`).
- Use [Conventional Commits](https://www.conventionalcommits.org/):
  - `feat:` — new user-facing capability
  - `fix:` — bug fix
  - `security:` — security hardening or audit fix
  - `style:` — formatting-only change (Prettier / Ruff)
  - `test:` — tests without production behavior changes
  - `ci:` — GitHub Actions or build pipeline updates
  - `docs:` — documentation updates
- Keep pull requests focused and small; fill out `.github/pull_request_template.md`.
- Update relevant documentation (`docs/API_SPECIFICATION.md`, `docs/GUI_GUIDELINES.md`, `docs/HANDOFF.md`, `CHANGELOG.md`) when behavior changes.

## CI Checks Required Before Merge

Every pull request targeting `main` or `develop` runs:
1. **Backend:** Ruff lint/format, `mypy app`, full Pytest suite (Chromium/Firefox/WebKit), coverage & JUnit artifacts.
2. **PostgreSQL 16 Migrations:** Single-head check, `alembic upgrade head`, downgrade/upgrade round-trip, 26-table/index verification, idempotent `[DEMO]` seed, and `/api/v1/health/ready` probe.
3. **Frontend:** ESLint, Prettier, `tsc -b --noEmit`, Vitest with V8 coverage & JUnit report, Vite production build.
4. **Playwright E2E Smoke:** Built SPA + live seeded FastAPI backend smoke navigation across Login, Dashboard, Projects, Schedules, and Bug Tracker.
5. **Security Audits:** `pip-audit` on frozen production export and `npm audit --omit=dev`.
6. **Docker Build Verification:** Dev/prod Compose config validation, non-root backend image import probe, and multi-stage Nginx `nginx -t` check.

## Release Preparation

Maintainers prepare releases by pushing a SemVer Git tag (`vMAJOR.MINOR.PATCH[-prerelease]`) after updating `CHANGELOG.md`. The `Prepare Draft Release` workflow builds the frontend bundle, generates `SHA256SUMS.txt`, and opens a **draft** GitHub Release for manual review and approval before publishing. No automated public deployment is configured.

## Reporting Security Issues

Do **not** open public issues with exploit payloads, credentials, or exposed secrets. Report sensitive findings directly to the repository maintainer via private contact or GitHub Security Advisories if enabled.

