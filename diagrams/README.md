# Architecture Diagrams — TestFlow

Standalone Mermaid (`.mmd`) source files for every architecture, UML, deployment, and data-flow diagram used in [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md) and [docs/PROJECT_REPORT.md](../docs/PROJECT_REPORT.md). All 17 files render natively in GitHub, VS Code (Mermaid Preview), and [Mermaid Live Editor](https://mermaid.live/).

| # | File | Diagram Type | Coverage |
| :---: | :--- | :--- | :--- |
| 01 | `01_high_level_architecture.mmd` | `flowchart LR` | High-level system architecture |
| 02 | `02_backend_component.mmd` | `flowchart TD` | Backend modular monolith (94 paths / 120 ops, 26 tables, SSE, Scheduler, BrowserService) |
| 03 | `03_frontend_component.mmd` | `flowchart TD` | Frontend React 19 shell & 18 lazy-loaded feature pages (typed `fetch`, UI primitives) |
| 04 | `04_database_er.mmd` | `erDiagram` | Complete **26-table** PostgreSQL 16 ER diagram (Alembic `0001`–`0013_run_reliability`) |
| 05 | `05_use_case.mmd` | `flowchart LR` | Actor-to-use-case diagram (4 RBAC roles: Admin, Tester, Developer, Viewer; `UC-01`–`UC-13`) |
| 06 | `06_class_diagram.mmd` | `classDiagram` | Executors, AI adapter, Defect state machine & Report exporters |
| 07 | `07_seq_auth_flow.mmd` | `sequenceDiagram` | Login, JWT access/refresh & RBAC sequence |
| 08 | `08_seq_test_execution.mmd` | `sequenceDiagram` | Asynchronous API & Playwright Web test run sequence |
| 09 | `09_seq_ai_generation.mmd` | `sequenceDiagram` | Gemini AI draft generation & human-in-the-loop accept sequence |
| 10 | `10_activity_test_run.mmd` | `flowchart TD` | Activity diagram for automated test run execution |
| 11 | `11_activity_defect_lifecycle.mmd` | `stateDiagram-v2` | 7-state defect lifecycle state machine |
| 12 | `12_deployment.mmd` | `flowchart TB` | Windows 11 / Docker Compose (Nginx lazy DNS + SSE) & 6-job GitHub Actions CI + Draft Release |
| 13 | `13_dfd_level_0.mmd` | `flowchart LR` | Data Flow Diagram — Level 0 (Context) |
| 14 | `14_dfd_level_1.mmd` | `flowchart TB` | Data Flow Diagram — Level 1 (Processes 1.0–10.0, Stores D1–D6) |
| 15 | `15_api_communication_flow.mmd` | `sequenceDiagram` | End-to-end SPA → FastAPI → PostgreSQL request/error flow |
| 16 | `16_execution_lifecycle.mmd` | `stateDiagram-v2` | Run & case lifecycle incl. `pending_manual`, `interrupted`, `Idempotency-Key` & retries |
| 17 | `17_sse_monitoring_sequence.mmd` | `sequenceDiagram` | Real-time SSE execution monitoring (`FR-043`, `Last-Event-ID`, heartbeat, polling fallback) |
