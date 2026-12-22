# Tests — TestFlow

Top-level test overview & artifacts directory:
- **Backend unit & integration tests (Pytest):** `backend/tests/` (`uv run pytest`)
- **Frontend unit & component tests (Vitest + RTL):** `frontend/src/__tests__/` (`npm run test`)
- **End-to-end tests (Playwright):** `frontend/e2e/` (`npm run test:e2e`, configured by `frontend/playwright.config.ts` so Node resolves `@playwright/test` cleanly from `frontend/node_modules`).
- Cross-cutting test plans, fixtures, and future integration suites are organized under `tests/`.
