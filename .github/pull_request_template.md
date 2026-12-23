## Summary
<!-- What does this PR change and why? Link related issues or SRS IDs (e.g. FR-026, QA-BUG-007). -->

## Type of Change
- [ ] Feature (`feat`)
- [ ] Bug fix (`fix`)
- [ ] Security hardening (`security`)
- [ ] Refactor / formatting (`refactor` / `style`)
- [ ] Tests (`test`)
- [ ] CI / Docker / tooling (`ci`)
- [ ] Documentation (`docs`)

## Changes Made
-

## Verification Evidence
<!-- Paste actual command outputs or CI run URL. Do not fabricate metrics or coverage numbers. -->
- [ ] Backend: `ruff check .`, `ruff format --check .`, `mypy app`, `pytest --cov=app`
- [ ] PostgreSQL 16 migration validation (if schema/Alembic changed)
- [ ] Frontend: `eslint .`, `prettier --check`, `tsc -b --noEmit`, `vitest run --coverage`, `npm run build`
- [ ] Playwright E2E smoke test (if routing, auth, or shell changed)
- [ ] Visual review / screenshots attached (if UI changed)

## Safety & Compliance Checklist
- [ ] Preserves the locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`) — no unapproved redesign
- [ ] Maintains modular monolith boundaries and RBAC/project-level authorization
- [ ] No hardcoded mock data in production paths
- [ ] No secrets, `.env` files, API keys, JWTs, or database dumps committed
- [ ] Database changes include reversible Alembic migrations and preserve SQLite demo compatibility
- [ ] Updated relevant docs (`README.md`, `CHANGELOG.md`, `docs/API_SPECIFICATION.md`, `docs/HANDOFF.md`)

## Viva / Architecture Notes
<!-- Briefly explain any important design decision or trade-off introduced by this PR. -->

