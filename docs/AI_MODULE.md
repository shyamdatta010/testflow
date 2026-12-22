# AI-Assisted Test Case Generation Module — TestFlow

**Last Updated:** 2026-12-22  
**Model Default:** `gemini-4-hydrogen` (`GEMINI_MODEL` env override)  
**SDK:** Official `google-genai` >= 3.8.0 (Interactions API, `store=False`)

---

## 1. Purpose & Supported Inputs

Generates structured, human-reviewable test case drafts from:
- Software requirements (`software_requirement`)
- User stories (`user_story`)
- Feature descriptions (`feature_description`)
- Acceptance criteria (`acceptance_criteria`)
- API specifications (`api_spec`)

Drafts cover **positive**, **negative**, **boundary**, and **edge-case** scenarios and apply **Equivalence Partitioning (EP)** and **Boundary Value Analysis (BVA)** when numeric, length, date, or enum constraints are present.

---

## 2. Security, Privacy & Reliability Safeguards

- **Backend-only credentials:** `GEMINI_API_KEY` is read strictly from backend environment variables (`.env`), never returned in HTTP responses, never logged, and never bundled into the frontend.
- **No retention (`store=False`):** Requests opt out of server-side interaction storage so user requirements and API specs are not retained.
- **Prompt-injection delimiting:** Untrusted user specification text is wrapped inside explicit delimiters instructing the model not to follow embedded instructions.
- **Strict schema validation:** Responses must pass both Gemini's JSON Schema constraint (`response_format`) and strict Pydantic v2 validation (`AIGeneratedBatch.model_validate_json`). Empty, non-JSON, or malformed responses are rejected with `502 Bad Gateway` and recorded as `failed` jobs.
- **Never auto-executed:** Every accepted AI draft is stored in `test_cases` with `source="ai_generated"`, `type="manual"`, `execution_type="manual"`, and `status="draft"`. Humans must review, edit, approve, and explicitly promote or automate any case.
- **Per-user rate limiting:** `SlidingWindowRateLimiter` defaults to `10 requests / 60 seconds` per user (`429 Too Many Requests` with `Retry-After` header).
- **Graceful offline fallback:** Without `GEMINI_API_KEY` (or during `429`/`503` outages), `/ai/generate-test-cases` returns an honest structured error while **all core TestFlow modules remain 100% functional**.

---

## 3. Known Limitations

1. **In-process rate limiter:** `SlidingWindowRateLimiter` lives in backend process memory and resets on server restart; multi-worker deployments should swap it for Redis.
2. **Manual QA review required:** LLMs can hallucinate edge cases, miss domain-specific business rules, or suggest incorrect expected results. AI drafts are starting points, not verified oracles.
3. **No automatic script generation/execution:** TestFlow intentionally does not ask Gemini to emit executable Python/Playwright/shell scripts to avoid unsafe execution and brittle selectors.
4. **Input size cap:** Requests are bounded to `12,000` characters per prompt and `1–12` generated drafts per call to control latency and cost.
5. **External API dependency:** Live generation requires internet access and a valid `GEMINI_API_KEY` with available quota. Unit and integration tests mock the `AITestGenerator` protocol so CI never depends on live tokens.

