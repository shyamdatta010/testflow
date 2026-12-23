# TestFlow — Final Academic Release Checklist (`v2.0.0` Candidate)

Use this checklist before creating and pushing the final Git release tag. **Do NOT tag or publish without explicit maintainer approval.**

## 1. Functional & Requirements Sign-Off
- [x] `FR-001`–`FR-056` and `NFR-001`–`NFR-017` audited honestly in [RELEASE_READINESS_AUDIT.md](RELEASE_READINESS_AUDIT.md).
- [x] `QA-BUG-006` (`Viewer` RBAC) and `QA-BUG-007` (JSON `1.0` `FR-016`) verified **CLOSED**.
- [x] Pending/unavailable items disclosed truthfully (live `GEMINI_API_KEY` test, local Windows WSL 2 Docker/PG16 drill).
- [x] Locked dark monochrome GUI (`docs/GUI_GUIDELINES.md`) preserved across all 18 pages (`docs/assets/ux/after/`).

## 2. Database, Reliability & Security Sign-Off
- [x] Single Alembic head `0013_run_reliability` verified on live PostgreSQL 16 (`0001→0013`, `0013→0012→0013`, `26/26` tables, `99` indexes).
- [x] Clean scratch SQLite seed verified idempotent (×2), `/health/live` `ok`, `/health/ready` `ready`, backup/restore SHA-256 verified (`532,480` B).
- [x] Security Audits 1 & 2 documented (`SEC-001`–`SEC-005`, `SEC-201`–`SEC-204`).
- [x] Git history secret scan confirms **0 real secrets committed**; `.env` / `.env.production` remain gitignored.
- [x] `npm audit --omit=dev` = **`0` vulnerabilities**; `pip-audit` = **`0` new CVEs** (`pillow 13.0.0` `CVE-2026-137940` documented unreachable).
- [x] Docker dev/prod Compose configs validated, non-root backend import ok, Nginx `nginx -t` ok in CI.

## 3. Quality Gates & Automated CI Sign-Off
- [x] Backend: Ruff clean, `mypy app` (`0` issues across `91` files), **`72/72` Pytest passed (`88%` coverage)**.
- [x] Frontend: ESLint/Prettier/`tsc -b --noEmit` clean, **`11/11` files / `33/33` Vitest passed (`69.46%` stmts / `72.56%` branch)**, `vite build` clean (`319.56 kB` / `98.46 kB` gzip).
- [x] Playwright E2E smoke passed against built `frontend/dist` + live seeded backend.
- [x] GitHub Actions Run [`51362144942`](https://github.com/shyamdatta010/testflow/actions/runs/51362144942) (**6 / 6 jobs `success`**).

## 4. Academic & Release Documentation Sign-Off
- [x] All **17** Mermaid diagrams synchronized in [diagrams/](../diagrams/README.md) (`26` tables, `4` roles, `18` pages, SSE, Scheduler, `interrupted`).
- [x] `docs/ARCHITECTURE.md` (§19) and `docs/DECISIONS.md` (`ADR-001`–`ADR-014`) updated.
- [x] 26-section [PROJECT_REPORT.md](PROJECT_REPORT.md) updated with verified final metrics.
- [x] [VIVA_QA.md](VIVA_QA.md) expanded to **100** Q&As across all 12 required topics.
- [x] [DEMO_SCRIPT.md](DEMO_SCRIPT.md), [USER_MANUAL.md](USER_MANUAL.md), and [RELEASE_NOTES.md](RELEASE_NOTES.md) created.
- [x] `README.md`, `CHANGELOG.md`, and `docs/HANDOFF.md` updated.

## 5. Final Release Tagging & Approval Steps *(Awaiting User Approval)*
- [ ] User approves recommended SemVer version (**`v2.0.0`** — or alternative `v1.6.0`).
- [ ] Commit final release documentation checkpoint on `main` and push to `origin/main`.
- [ ] Verify CI runs green on the final checkpoint commit.
- [ ] Create and push approved annotated tag:
  ```powershell
  git tag -a v2.0.0 -m "TestFlow v2.0.0 — Final Academic Release"
  git push origin v2.0.0
  ```
- [ ] Confirm `.github/workflows/release.yml` creates the **draft** GitHub Release (`frontend/dist` archive + `SHA256SUMS.txt` + `CHANGELOG.md` notes).
- [ ] Manually review and publish the draft release inside GitHub Releases UI (no automatic public deployment).
