"""Idempotent demonstration data seeder for TestFlow (local viva / demo use only).

Every seeded user, project, test case, run, defect, report, and log is explicitly
labeled with ``[DEMO]`` or uses the ``@demo.testflow.org`` domain so demonstration
data can never be confused with real production records.

Usage (from backend/ directory):
    uv run python scripts/seed_demo.py
"""

from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import dispose_engine, get_engine, get_session_factory  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.ai_job import AIGenerationJob  # noqa: E402
from app.models.api_testing import (  # noqa: E402
    ApiCollection,
    ApiRequestHistory,
    ApiSavedRequest,
)
from app.models.base import Base  # noqa: E402
from app.models.defect import Defect, DefectComment  # noqa: E402
from app.models.enums import (  # noqa: E402
    DefectPriority,
    DefectSeverity,
    DefectStatus,
    ExecutionType,
    ProjectStatus,
    ReportFormat,
    ResultStatus,
    RunStatus,
    TestCaseType,
    TestCategory,
    TestPriority,
    TestSource,
    TestStatus,
    UserRole,
)
from app.models.execution import TestResult, TestRun  # noqa: E402
from app.models.project import Project, ProjectMember  # noqa: E402
from app.models.report import ActivityLog, Report  # noqa: E402
from app.models.testing import TestCase, TestStep, TestSuite  # noqa: E402
from app.models.user import User  # noqa: E402

DEMO_TARGET_URL = "http://127.0.0.1:8001"

DEMO_USERS = [
    (
        "demo.admin@demo.testflow.org",
        "Ananya Sharma (Demo Admin)",
        "DemoAdmin!2026",
        UserRole.ADMIN,
    ),
    (
        "demo.tester@demo.testflow.org",
        "Rohan Mehta (Demo Tester)",
        "DemoTester!2026",
        UserRole.TESTER,
    ),
    ("demo.dev@demo.testflow.org", "Kabir Nair (Demo Dev)", "DemoDev!2026", UserRole.DEVELOPER),
    (
        "demo.viewer@demo.testflow.org",
        "Meera Patel (Demo Viewer)",
        "DemoViewer!2026",
        UserRole.VIEWER,
    ),
]


async def _get_or_create_user(
    session: AsyncSession, email: str, full_name: str, password: str, role: UserRole
) -> User:
    existing = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing:
        return existing
    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        role=role.value,
        is_active=True,
    )
    session.add(user)
    await session.flush()
    return user


async def _get_or_create_project(
    session: AsyncSession,
    *,
    key: str,
    name: str,
    description: str,
    base_url: str,
    owner: User,
    members: list[tuple[User, UserRole]],
) -> Project:
    existing = (
        await session.execute(select(Project).where(Project.key == key))
    ).scalar_one_or_none()
    if existing:
        return existing
    project = Project(
        key=key,
        name=name,
        description=description,
        base_url=base_url,
        status=ProjectStatus.ACTIVE.value,
        created_by=owner.id,
    )
    session.add(project)
    await session.flush()
    for user, role in members:
        session.add(
            ProjectMember(
                project_id=project.id,
                user_id=user.id,
                project_role=role.value,
            )
        )
    await session.flush()
    return project


async def _get_or_create_suite(
    session: AsyncSession, *, project: Project, name: str, description: str, creator: User
) -> TestSuite:
    existing = (
        await session.execute(
            select(TestSuite).where(TestSuite.project_id == project.id, TestSuite.name == name)
        )
    ).scalar_one_or_none()
    if existing:
        return existing
    suite = TestSuite(
        project_id=project.id,
        name=name,
        description=description,
        created_by=creator.id,
    )
    session.add(suite)
    await session.flush()
    return suite


async def _get_or_create_case(
    session: AsyncSession,
    *,
    project: Project,
    suite: TestSuite,
    creator: User,
    code: str,
    title: str,
    description: str,
    case_type: TestCaseType,
    category: TestCategory,
    execution_type: ExecutionType,
    priority: TestPriority,
    status: TestStatus = TestStatus.ACTIVE,
    source: TestSource = TestSource.MANUAL,
    tags: list[str] | None = None,
    preconditions: str = "",
    expected_result: str = "",
    request_config: dict[str, object] | None = None,
    steps: list[dict[str, object]] | None = None,
) -> TestCase:
    existing = (
        await session.execute(
            select(TestCase).where(TestCase.project_id == project.id, TestCase.code == code)
        )
    ).scalar_one_or_none()
    if existing:
        return existing
    tc = TestCase(
        project_id=project.id,
        suite_id=suite.id,
        code=code,
        title=title,
        description=description,
        type=case_type.value,
        category=category.value,
        execution_type=execution_type.value,
        priority=priority.value,
        status=status.value,
        source=source.value,
        tags=tags or ["demo"],
        preconditions=preconditions,
        expected_result=expected_result,
        request_config=request_config,
        created_by=creator.id,
    )
    session.add(tc)
    await session.flush()
    for idx, step in enumerate(steps or [], start=1):
        session.add(
            TestStep(
                test_case_id=tc.id,
                step_order=idx,
                action=str(step["action"]),
                selector=str(step.get("selector", "")),
                input_value=str(step.get("input_value", "")),
                expected_value=str(step.get("expected_value", "")),
                timeout_ms=int(step["timeout_ms"]) if step.get("timeout_ms") is not None else 5000,
            )
        )
    await session.flush()
    return tc


async def _ensure_sqlite_schema() -> None:
    """Create ORM tables on SQLite demo DBs (PostgreSQL uses Alembic 0001-0008)."""
    """Create ORM tables on SQLite demo DBs (PostgreSQL uses Alembic 0001-0009)."""
    if get_settings().database_url.startswith("sqlite"):
        import app.models  # noqa: F401

        async with get_engine().begin() as conn:
            await conn.run_sync(Base.metadata.create_all)


async def _seed_demo_viewer(session: AsyncSession) -> None:
    """Idempotently add the [DEMO] read-only Viewer user to DEMOSHOP only (not DEMOAPI)."""
    viewer = await _get_or_create_user(session, *DEMO_USERS[3])
    shop = (
        await session.execute(select(Project).where(Project.key == "DEMOSHOP"))
    ).scalar_one_or_none()
    if shop is None:
        return
    existing_mem = (
        await session.execute(
            select(ProjectMember).where(
                ProjectMember.project_id == shop.id,
                ProjectMember.user_id == viewer.id,
            )
        )
    ).scalar_one_or_none()
    if existing_mem is None:
        session.add(
            ProjectMember(
                project_id=shop.id,
                user_id=viewer.id,
                project_role=UserRole.VIEWER.value,
            )
        )
        await session.flush()


async def _seed_demo_requirements(session: AsyncSession) -> None:
    """Idempotently seed [DEMO] requirements & many-to-many RTM links across demo projects."""
    from app.models.enums import RequirementCategory, RequirementMoscow, RequirementStatus
    from app.models.requirement import Requirement, RequirementTestCaseLink

    existing_count = (await session.execute(select(Requirement.id).limit(1))).scalar_one_or_none()
    if existing_count is not None:
        return

    shop = (
        await session.execute(select(Project).where(Project.key == "DEMOSHOP"))
    ).scalar_one_or_none()
    api_proj = (
        await session.execute(select(Project).where(Project.key == "DEMOAPI"))
    ).scalar_one_or_none()
    admin = (
        await session.execute(select(User).where(User.email == DEMO_USERS[0][0]))
    ).scalar_one_or_none()
    tester = (
        await session.execute(select(User).where(User.email == DEMO_USERS[1][0]))
    ).scalar_one_or_none()
    dev = (
        await session.execute(select(User).where(User.email == DEMO_USERS[2][0]))
    ).scalar_one_or_none()
    if not (shop and api_proj and admin and tester and dev):
        return

    all_cases = {c.code: c for c in (await session.execute(select(TestCase))).scalars().all()}

    req_defs = [
        (
            shop,
            "DEMOSHOP-FR-001",
            "[DEMO] User authentication & welcome greeting",
            "Registered shoppers can authenticate on /login with valid credentials "
            "and view greeting.",
            RequirementCategory.FUNCTIONAL,
            "Valid login shows 'Welcome Demo Tester'; invalid password displays error banner.",
            TestPriority.CRITICAL,
            RequirementMoscow.MUST_HAVE,
            RequirementStatus.IMPLEMENTED,
            "1.0",
            tester,
            ["DEMOSHOP-TC-001", "DEMOSHOP-TC-002"],
        ),
        (
            shop,
            "DEMOSHOP-FR-002",
            "[DEMO] Order checkout & terms validation",
            "Checkout form accepts valid orders and rejects submission without accepted terms.",
            RequirementCategory.FUNCTIONAL,
            "Submitting with terms accepted confirms order; unchecked terms displays inline error.",
            TestPriority.HIGH,
            RequirementMoscow.MUST_HAVE,
            RequirementStatus.IMPLEMENTED,
            "1.1",
            dev,
            ["DEMOSHOP-TC-003", "DEMOSHOP-TC-004"],
        ),
        (
            shop,
            "DEMOSHOP-FR-003",
            "[DEMO] Order summary page navigation",
            "Users can navigate from playground to order summary with visible heading.",
            RequirementCategory.FUNCTIONAL,
            "Clicking #nav-summary redirects to /playground/summary and renders #summary-heading.",
            TestPriority.MEDIUM,
            RequirementMoscow.SHOULD_HAVE,
            RequirementStatus.IN_PROGRESS,
            "1.0",
            tester,
            ["DEMOSHOP-TC-005"],
        ),
        (
            shop,
            "DEMOSHOP-FR-004",
            "[DEMO] Empty email inline boundary validation",
            "Submitting login form with empty email shows inline validation message.",
            RequirementCategory.FUNCTIONAL,
            "Empty email prevented client-side prior to request submission.",
            TestPriority.LOW,
            RequirementMoscow.COULD_HAVE,
            RequirementStatus.APPROVED,
            "1.0",
            tester,
            ["DEMOSHOP-TC-006"],
        ),
        (
            shop,
            "DEMOSHOP-NFR-001",
            "[DEMO] Mobile checkout responsive viewport",
            "Storefront remains usable at 390px viewport width without horizontal overflow.",
            RequirementCategory.NON_FUNCTIONAL,
            "scrollWidth <= innerWidth on 390x844 mobile viewport.",
            TestPriority.MEDIUM,
            RequirementMoscow.SHOULD_HAVE,
            RequirementStatus.APPROVED,
            "1.0",
            admin,
            [],  # intentionally untested!
        ),
        (
            api_proj,
            "DEMOAPI-FR-001",
            "[DEMO] API liveness health probe",
            "GET /health returns HTTP 200 JSON with status=healthy under 500ms.",
            RequirementCategory.FUNCTIONAL,
            "200 OK JSON response containing status='healthy' in < 500ms.",
            TestPriority.CRITICAL,
            RequirementMoscow.MUST_HAVE,
            RequirementStatus.IMPLEMENTED,
            "1.0",
            admin,
            ["DEMOAPI-TC-001"],
        ),
        (
            api_proj,
            "DEMOAPI-FR-002",
            "[DEMO] Catalog & item creation endpoints",
            "REST API lists catalog items and handles creation payloads reliably.",
            RequirementCategory.FUNCTIONAL,
            "GET /api/items returns JSON list; POST /api/items creates record.",
            TestPriority.HIGH,
            RequirementMoscow.MUST_HAVE,
            RequirementStatus.IMPLEMENTED,
            "1.0",
            dev,
            ["DEMOAPI-TC-002", "DEMOAPI-TC-003"],
        ),
        (
            api_proj,
            "DEMOAPI-FR-003",
            "[DEMO] Graceful error handling on /api/fail",
            "Failure probe endpoint returns documented error semantics.",
            RequirementCategory.FUNCTIONAL,
            "Returns expected HTTP status without unhandled exception.",
            TestPriority.MEDIUM,
            RequirementMoscow.SHOULD_HAVE,
            RequirementStatus.IN_PROGRESS,
            "1.0",
            dev,
            ["DEMOAPI-TC-004"],
        ),
        (
            api_proj,
            "DEMOAPI-NFR-001",
            "[DEMO] Bearer authentication enforcement",
            "Protected endpoints reject missing or invalid Bearer tokens with 401.",
            RequirementCategory.NON_FUNCTIONAL,
            "GET /api/secure-bearer without Authorization header returns 401.",
            TestPriority.CRITICAL,
            RequirementMoscow.MUST_HAVE,
            RequirementStatus.IMPLEMENTED,
            "1.0",
            admin,
            ["DEMOAPI-TC-005"],
        ),
        (
            api_proj,
            "DEMOAPI-NFR-002",
            "[DEMO] Keyboard accessibility traversal",
            "Manual QA confirms Tab order and visible focus rings across views.",
            RequirementCategory.NON_FUNCTIONAL,
            "All interactive elements reachable via keyboard only.",
            TestPriority.MEDIUM,
            RequirementMoscow.COULD_HAVE,
            RequirementStatus.APPROVED,
            "1.0",
            tester,
            ["DEMOAPI-TC-006"],
        ),
        (
            api_proj,
            "DEMOAPI-FR-004",
            "[DEMO] Webhook event retries (deprecated scope)",
            "Legacy webhook retry scope retained only for historical audit reference.",
            RequirementCategory.FUNCTIONAL,
            "Deprecated — excluded from active RTM denominator.",
            TestPriority.LOW,
            RequirementMoscow.WONT_HAVE,
            RequirementStatus.DEPRECATED,
            "0.9",
            admin,
            [],
        ),
    ]

    for (
        proj,
        code,
        title,
        desc,
        cat,
        criteria,
        prio,
        moscow,
        rstat,
        ver,
        owner,
        tc_codes,
    ) in req_defs:
        req = Requirement(
            project_id=proj.id,
            code=code,
            title=title,
            description=desc,
            category=cat.value,
            acceptance_criteria=criteria,
            priority=prio.value,
            moscow=moscow.value,
            status=rstat.value,
            version=ver,
            owner_id=owner.id,
            created_by=admin.id,
        )
        session.add(req)
        await session.flush()
        for tcc in tc_codes:
            tc = all_cases.get(tcc)
            if tc is not None:
                session.add(
                    RequirementTestCaseLink(
                        requirement_id=req.id,
                        test_case_id=tc.id,
                        linked_by=admin.id,
                    )
                )
    await session.flush()


async def seed_demo_data() -> None:
    """Populate realistic, clearly marked [DEMO] data idempotently."""
    await _ensure_sqlite_schema()
    factory = get_session_factory()
    async with factory() as session:
        # Check whether demo data already seeded
        already_seeded = (
            await session.execute(select(Project).where(Project.key == "DEMOSHOP"))
        ).scalar_one_or_none()
        if already_seeded is not None:
            await _seed_demo_viewer(session)
            await _seed_demo_requirements(session)
            await session.commit()
            print(
                "[seed_demo] Demo data already exists (project DEMOSHOP found); ensured RTM seed."
            )
            return

        now = datetime.now(UTC)

        # 1. Users
        admin = await _get_or_create_user(session, *DEMO_USERS[0])
        tester = await _get_or_create_user(session, *DEMO_USERS[1])
        dev = await _get_or_create_user(session, *DEMO_USERS[2])

        # 2. Projects
        shop = await _get_or_create_project(
            session,
            key="DEMOSHOP",
            name="[DEMO] ShopFlow Storefront",
            description=(
                "Demonstration e-commerce web application targeting the local controlled "
                "TestFlow demo_target service (http://127.0.0.1:8001)."
            ),
            base_url=DEMO_TARGET_URL,
            owner=admin,
            members=[
                (admin, UserRole.ADMIN),
                (tester, UserRole.TESTER),
                (dev, UserRole.DEVELOPER),
            ],
        )
        api_proj = await _get_or_create_project(
            session,
            key="DEMOAPI",
            name="[DEMO] TaskPulse REST API",
            description=(
                "Demonstration REST API test suite validating status codes, JSON schemas, "
                "latency thresholds, and authentication headers."
            ),
            base_url=DEMO_TARGET_URL,
            owner=admin,
            members=[
                (admin, UserRole.ADMIN),
                (tester, UserRole.TESTER),
                (dev, UserRole.DEVELOPER),
            ],
        )

        # 3. Suites
        auth_suite = await _get_or_create_suite(
            session,
            project=shop,
            name="Authentication & Access",
            description="Login form validation, session redirect, and invalid credential handling.",
            creator=tester,
        )
        order_suite = await _get_or_create_suite(
            session,
            project=shop,
            name="Order Playground Flow",
            description="End-to-end Playwright low-code steps exercising /playground.",
            creator=tester,
        )
        api_suite = await _get_or_create_suite(
            session,
            project=api_proj,
            name="Catalog REST API",
            description="CRUD requests, auth guards, and negative 500 handling.",
            creator=tester,
        )
        smoke_suite = await _get_or_create_suite(
            session,
            project=api_proj,
            name="Smoke & Health Checks",
            description="Fast release-gate health and latency assertions.",
            creator=admin,
        )

        # 4. Test Cases (real runnable steps targeting demo_target!)
        tc_login_ok = await _get_or_create_case(
            session,
            project=shop,
            suite=auth_suite,
            creator=tester,
            code="DEMOSHOP-TC-001",
            title="[DEMO] Login with valid demo credentials",
            description="Submits valid demo credentials on /login and checks welcome banner.",
            case_type=TestCaseType.WEB,
            category=TestCategory.SMOKE,
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority.CRITICAL,
            tags=["demo", "smoke", "auth"],
            preconditions="demo_target running on http://127.0.0.1:8001",
            expected_result="Page displays 'Welcome Demo Tester'.",
            steps=[
                {"action": "goto", "input_value": f"{DEMO_TARGET_URL}/login"},
                {"action": "assert_title", "expected_value": "Demo Shop Login"},
                {
                    "action": "fill",
                    "selector": "input[name='email']",
                    "input_value": "demo@testflow.org",
                },
                {
                    "action": "fill",
                    "selector": "input[name='password']",
                    "input_value": "DemoPass1",
                },
                {"action": "click", "selector": "button[type='submit']"},
                {
                    "action": "assert_text",
                    "selector": "#welcome",
                    "expected_value": "Welcome Demo Tester",
                },
            ],
        )
        tc_login_bad = await _get_or_create_case(
            session,
            project=shop,
            suite=auth_suite,
            creator=tester,
            code="DEMOSHOP-TC-002",
            title="[DEMO] Reject invalid password on login",
            description="Verifies unauthorized feedback message for wrong password.",
            case_type=TestCaseType.WEB,
            category=TestCategory.REGRESSION,
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority.HIGH,
            tags=["demo", "negative", "auth"],
            preconditions="demo_target running on http://127.0.0.1:8001",
            expected_result="Error element #error displays 'Invalid demo credentials'.",
            steps=[
                {"action": "goto", "input_value": f"{DEMO_TARGET_URL}/login"},
                {
                    "action": "fill",
                    "selector": "input[name='email']",
                    "input_value": "demo@testflow.org",
                },
                {
                    "action": "fill",
                    "selector": "input[name='password']",
                    "input_value": "WrongPass!",
                },
                {"action": "click", "selector": "button[type='submit']"},
                {
                    "action": "assert_text",
                    "selector": "#error",
                    "expected_value": "Invalid demo credentials",
                },
            ],
        )
        tc_order_ok = await _get_or_create_case(
            session,
            project=shop,
            suite=order_suite,
            creator=tester,
            code="DEMOSHOP-TC-003",
            title="[DEMO] Submit playground order with express shipping",
            description="Exercises fill, select, check, click, wait_for, and assert_text actions.",
            case_type=TestCaseType.WEB,
            category=TestCategory.FUNCTIONAL,
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority.HIGH,
            tags=["demo", "e2e", "playground"],
            preconditions="demo_target /playground accessible.",
            expected_result="Order confirmation appears for Ananya via express shipping.",
            steps=[
                {"action": "goto", "input_value": f"{DEMO_TARGET_URL}/playground"},
                {"action": "fill", "selector": "#customer-name", "input_value": "Ananya"},
                {"action": "select", "selector": "#shipping-method", "input_value": "express"},
                {"action": "check", "selector": "#accept-terms"},
                {"action": "click", "selector": "#place-order"},
                {"action": "wait_for", "selector": "#order-status", "timeout_ms": 3000},
                {
                    "action": "assert_text",
                    "selector": "#order-status",
                    "expected_value": "Order confirmed for Ananya via express shipping",
                },
            ],
        )
        tc_order_terms = await _get_or_create_case(
            session,
            project=shop,
            suite=order_suite,
            creator=tester,
            code="DEMOSHOP-TC-004",
            title="[DEMO] Require terms checkbox before order submission",
            description="Ensures validation warns when terms remain unchecked.",
            case_type=TestCaseType.WEB,
            category=TestCategory.FUNCTIONAL,
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority.MEDIUM,
            tags=["demo", "validation"],
            preconditions="demo_target /playground accessible.",
            expected_result="Validation message asks user to accept terms.",
            steps=[
                {"action": "goto", "input_value": f"{DEMO_TARGET_URL}/playground"},
                {"action": "fill", "selector": "#customer-name", "input_value": "Rohan"},
                {"action": "click", "selector": "#place-order"},
                {"action": "wait_for", "selector": "#order-status", "timeout_ms": 3000},
                {
                    "action": "assert_text",
                    "selector": "#order-status",
                    "expected_value": "Please accept the terms",
                },
            ],
        )
        tc_summary_nav = await _get_or_create_case(
            session,
            project=shop,
            suite=order_suite,
            creator=tester,
            code="DEMOSHOP-TC-005",
            title="[DEMO] Navigate from playground to order summary",
            description="Verifies URL navigation and visible heading.",
            case_type=TestCaseType.WEB,
            category=TestCategory.INTEGRATION,
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority.MEDIUM,
            tags=["demo", "navigation"],
            expected_result="Navigates to /playground/summary.",
            steps=[
                {"action": "goto", "input_value": f"{DEMO_TARGET_URL}/playground"},
                {"action": "click", "selector": "#nav-summary"},
                {"action": "assert_url", "expected_value": "/playground/summary"},
                {"action": "assert_visible", "selector": "#summary-heading"},
            ],
        )
        tc_ai_draft = await _get_or_create_case(
            session,
            project=shop,
            suite=auth_suite,
            creator=tester,
            code="DEMOSHOP-TC-006",
            title="[DEMO] Empty email field validation (AI draft)",
            description="Boundary-value test drafted via AI module and awaiting tester review.",
            case_type=TestCaseType.MANUAL,
            category=TestCategory.FUNCTIONAL,
            execution_type=ExecutionType.MANUAL,
            priority=TestPriority.LOW,
            status=TestStatus.DRAFT,
            source=TestSource.AI_GENERATED,
            tags=["demo", "ai-draft", "bva"],
            preconditions="User is on /login page.",
            expected_result="Inline validation prevents submission with blank email.",
        )

        # API Project Cases
        tc_api_health = await _get_or_create_case(
            session,
            project=api_proj,
            suite=smoke_suite,
            creator=admin,
            code="DEMOAPI-TC-001",
            title="[DEMO] GET /health returns 200 healthy",
            description="Checks demo_target liveness response and latency threshold.",
            case_type=TestCaseType.API,
            category=TestCategory.SMOKE,
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority.CRITICAL,
            tags=["demo", "api", "smoke"],
            expected_result="HTTP 200 with status=healthy under 500ms.",
            request_config={
                "method": "GET",
                "url": f"{DEMO_TARGET_URL}/health",
                "assertions": [
                    {"field": "status_code", "operator": "eq", "expected": 200},
                    {"field": "response_time_ms", "operator": "lt", "expected": 500},
                    {"field": "json_key", "operator": "eq", "key": "status", "expected": "healthy"},
                ],
            },
        )
        tc_api_items = await _get_or_create_case(
            session,
            project=api_proj,
            suite=api_suite,
            creator=tester,
            code="DEMOAPI-TC-002",
            title="[DEMO] GET /api/items lists catalog entries",
            description="Verifies JSON items array exists and content-type is application/json.",
            case_type=TestCaseType.API,
            category=TestCategory.FUNCTIONAL,
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority.HIGH,
            tags=["demo", "api", "catalog"],
            expected_result="HTTP 200 JSON containing 'items' key.",
            request_config={
                "method": "GET",
                "url": f"{DEMO_TARGET_URL}/api/items",
                "assertions": [
                    {"field": "status_code", "operator": "eq", "expected": 200},
                    {
                        "field": "content_type",
                        "operator": "contains",
                        "expected": "application/json",
                    },
                    {"field": "json_key", "operator": "exists", "key": "items"},
                ],
            },
        )
        tc_api_create = await _get_or_create_case(
            session,
            project=api_proj,
            suite=api_suite,
            creator=tester,
            code="DEMOAPI-TC-003",
            title="[DEMO] POST /api/items creates new item",
            description="Validates HTTP 201 creation echo payload.",
            case_type=TestCaseType.API,
            category=TestCategory.INTEGRATION,
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority.HIGH,
            tags=["demo", "api", "crud"],
            expected_result="HTTP 201 with created=true.",
            request_config={
                "method": "POST",
                "url": f"{DEMO_TARGET_URL}/api/items",
                "body": {"name": "Demo Keyboard", "price": 49.99},
                "assertions": [
                    {"field": "status_code", "operator": "eq", "expected": 201},
                    {"field": "json_key", "operator": "eq", "key": "created", "expected": True},
                ],
            },
        )
        tc_api_fail = await _get_or_create_case(
            session,
            project=api_proj,
            suite=api_suite,
            creator=tester,
            code="DEMOAPI-TC-004",
            title="[DEMO] GET /api/fail expects 200 (intentional failure demo)",
            description="Intentionally triggers a failed assertion to showcase defect creation.",
            case_type=TestCaseType.API,
            category=TestCategory.REGRESSION,
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority.MEDIUM,
            tags=["demo", "api", "failure-demo"],
            expected_result="HTTP 200 (actually returns 500 simulated failure).",
            request_config={
                "method": "GET",
                "url": f"{DEMO_TARGET_URL}/api/fail",
                "assertions": [
                    {"field": "status_code", "operator": "eq", "expected": 200},
                ],
            },
        )
        tc_api_auth_fail = await _get_or_create_case(
            session,
            project=api_proj,
            suite=smoke_suite,
            creator=tester,
            code="DEMOAPI-TC-005",
            title="[DEMO] GET /api/secure-bearer rejects missing token",
            description="Verifies 401 Unauthorized when no Bearer token is provided.",
            case_type=TestCaseType.API,
            category=TestCategory.REGRESSION,
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority.CRITICAL,
            tags=["demo", "api", "security"],
            expected_result="HTTP 401 unauthorized.",
            request_config={
                "method": "GET",
                "url": f"{DEMO_TARGET_URL}/api/secure-bearer",
                "assertions": [
                    {"field": "status_code", "operator": "eq", "expected": 401},
                ],
            },
        )
        tc_manual = await _get_or_create_case(
            session,
            project=api_proj,
            suite=api_suite,
            creator=dev,
            code="DEMOAPI-TC-006",
            title="[DEMO] Exploratory accessibility keyboard traversal",
            description="Manual QA checklist verifying Tab order and visible focus rings.",
            case_type=TestCaseType.MANUAL,
            category=TestCategory.FUNCTIONAL,
            execution_type=ExecutionType.MANUAL,
            priority=TestPriority.MEDIUM,
            tags=["demo", "manual", "a11y"],
            expected_result="Every interactive control reachable via keyboard.",
        )

        # 5. API Testing Collections, Saved Requests & History (zero real secrets!)
        col_smoke = ApiCollection(
            project_id=api_proj.id,
            name="[DEMO] Smoke Collection",
            description="Core health and catalog probes against demo_target.",
            created_by=tester.id,
        )
        col_auth = ApiCollection(
            project_id=api_proj.id,
            name="[DEMO] Security Checks",
            description="Negative authorization checks (tokens intentionally omitted when saved).",
            created_by=admin.id,
        )
        session.add_all([col_smoke, col_auth])
        await session.flush()

        req_health = ApiSavedRequest(
            project_id=api_proj.id,
            collection_id=col_smoke.id,
            name="Check Demo Health",
            method="GET",
            url=f"{DEMO_TARGET_URL}/health",
            params_json={},
            headers_json={"Accept": "application/json"},
            auth_config_json={"type": "none"},
            body_json=None,
            assertions_json=[{"field": "status_code", "operator": "eq", "expected": 200}],
            timeout_seconds=10,
            created_by=tester.id,
        )
        req_items = ApiSavedRequest(
            project_id=api_proj.id,
            collection_id=col_smoke.id,
            name="List Catalog Items",
            method="GET",
            url=f"{DEMO_TARGET_URL}/api/items",
            params_json={"limit": "10"},
            headers_json={"Accept": "application/json"},
            auth_config_json={"type": "none"},
            body_json=None,
            assertions_json=[{"field": "json_key", "operator": "exists", "key": "items"}],
            timeout_seconds=10,
            created_by=tester.id,
        )
        req_post = ApiSavedRequest(
            project_id=api_proj.id,
            collection_id=col_smoke.id,
            name="Create Demo Item",
            method="POST",
            url=f"{DEMO_TARGET_URL}/api/items",
            params_json={},
            headers_json={"Content-Type": "application/json"},
            auth_config_json={"type": "none"},
            body_json={"name": "Sample Monitor", "price": 199.0},
            assertions_json=[{"field": "status_code", "operator": "eq", "expected": 201}],
            timeout_seconds=10,
            created_by=tester.id,
        )
        req_bearer = ApiSavedRequest(
            project_id=api_proj.id,
            collection_id=col_auth.id,
            name="Verify Bearer Guard (Unauth)",
            method="GET",
            url=f"{DEMO_TARGET_URL}/api/secure-bearer",
            params_json={},
            headers_json={},
            auth_config_json={"type": "bearer"},
            body_json=None,
            assertions_json=[{"field": "status_code", "operator": "eq", "expected": 401}],
            timeout_seconds=10,
            created_by=admin.id,
        )
        session.add_all([req_health, req_items, req_post, req_bearer])
        await session.flush()

        for offset_h, req, code, ms, body, ok_a, tot_a in [
            (1, req_health, 200, 14, '{"status":"healthy","service":"demo-shop"}', 1, 1),
            (3, req_items, 200, 22, '{"items":[{"id":1,"name":"Widget"}],"count":2}', 1, 1),
            (5, req_post, 201, 28, '{"created":true,"item":{"name":"Sample Monitor"}}', 1, 1),
            (8, req_bearer, 401, 11, '{"error":"unauthorized"}', 1, 1),
        ]:
            session.add(
                ApiRequestHistory(
                    project_id=api_proj.id,
                    saved_request_id=req.id,
                    user_id=tester.id,
                    method=req.method,
                    url=req.url,
                    status_code=code,
                    response_time_ms=ms,
                    response_size_bytes=len(body.encode("utf-8")),
                    response_truncated=False,
                    response_content_type="application/json",
                    response_headers_json={"content-type": "application/json"},
                    response_body_preview=body,
                    assertions_json=req.assertions_json,
                    assertions_passed=ok_a,
                    assertions_total=tot_a,
                    executed_at=now - timedelta(hours=offset_h),
                )
            )

        # 6. Historical Test Runs & Results (spread across last 7 days for trend charts)
        run_specs = [
            (
                shop,
                auth_suite,
                "[DEMO] Nightly Auth Regression #1",
                6,
                [
                    (tc_login_ok, ResultStatus.PASSED, 1420),
                    (tc_login_bad, ResultStatus.PASSED, 1180),
                ],
            ),
            (
                shop,
                order_suite,
                "[DEMO] Order Playground Batch #2",
                4,
                [
                    (tc_order_ok, ResultStatus.PASSED, 2140),
                    (tc_order_terms, ResultStatus.FLAKY, 2650),
                    (tc_summary_nav, ResultStatus.PASSED, 980),
                ],
            ),
            (
                shop,
                auth_suite,
                "[DEMO] Release Candidate Smoke #3",
                1,
                [
                    (tc_login_ok, ResultStatus.PASSED, 1310),
                    (tc_login_bad, ResultStatus.PASSED, 1090),
                    (tc_ai_draft, ResultStatus.SKIPPED, 0),
                ],
            ),
            (
                api_proj,
                smoke_suite,
                "[DEMO] API Smoke Gate #1",
                5,
                [
                    (tc_api_health, ResultStatus.PASSED, 18),
                    (tc_api_auth_fail, ResultStatus.PASSED, 14),
                ],
            ),
            (
                api_proj,
                api_suite,
                "[DEMO] Catalog API Suite #2",
                2,
                [
                    (tc_api_items, ResultStatus.PASSED, 24),
                    (tc_api_create, ResultStatus.PASSED, 31),
                    (tc_api_fail, ResultStatus.FAILED, 19),
                    (tc_manual, ResultStatus.SKIPPED, 0),
                ],
            ),
            (
                api_proj,
                api_suite,
                "[DEMO] Pre-Demo Verification Run #3",
                0,
                [
                    (tc_api_health, ResultStatus.PASSED, 15),
                    (tc_api_items, ResultStatus.PASSED, 22),
                    (tc_api_create, ResultStatus.PASSED, 27),
                    (tc_api_fail, ResultStatus.FAILED, 17),
                ],
            ),
        ]

        latest_failed_result: TestResult | None = None
        latest_failed_run: TestRun | None = None
        total_pass = total_flaky = total_fail = 0
        for proj, suite, name, days_ago, items in run_specs:
            started = now - timedelta(days=days_ago, minutes=20)
            dur = sum(ms for _, _, ms in items)
            finished = started + timedelta(milliseconds=max(dur, 100))
            p = sum(1 for _, st, _ in items if st == ResultStatus.PASSED)
            fl = sum(1 for _, st, _ in items if st == ResultStatus.FLAKY)
            fa = sum(1 for _, st, _ in items if st == ResultStatus.FAILED)
            sk = sum(1 for _, st, _ in items if st == ResultStatus.SKIPPED)
            total_pass += p
            total_flaky += fl
            total_fail += fa
            run = TestRun(
                project_id=proj.id,
                suite_id=suite.id,
                name=name,
                trigger_type="manual",
                environment_url=DEMO_TARGET_URL,
                status=RunStatus.FAILED.value if fa > 0 else RunStatus.COMPLETED.value,
                total_count=len(items),
                passed_count=p,
                flaky_count=fl,
                failed_count=fa,
                skipped_count=sk,
                duration_ms=dur,
                started_at=started,
                finished_at=finished,
                created_at=started,
                triggered_by=tester.id,
            )
            session.add(run)
            await session.flush()
            for tc, st, ms in items:
                err = (
                    "Expected status_code == 200, received 500 (simulated failure)."
                    if st == ResultStatus.FAILED
                    else None
                )
                res = TestResult(
                    test_run_id=run.id,
                    test_case_id=tc.id,
                    status=st.value,
                    duration_ms=ms,
                    error_message=err,
                    actual_output={"demo_seeded": True, "status": st.value},
                    executed_at=finished,
                )
                session.add(res)
                await session.flush()
                if st == ResultStatus.FAILED:
                    latest_failed_result = res
                    latest_failed_run = run

        # 7. Defects across ALL 7 Kanban Lifecycle States
        defect_defs = [
            (
                api_proj,
                "DEMOAPI-BUG-001",
                "[DEMO] /api/fail returns HTTP 500 during regression",
                DefectSeverity.HIGH,
                DefectPriority.P1,
                DefectStatus.NEW,
                tc_api_fail.id,
                latest_failed_run.id if latest_failed_run else None,
                latest_failed_result.id if latest_failed_result else None,
                dev.id,
            ),
            (
                shop,
                "DEMOSHOP-BUG-001",
                "[DEMO] Intermittent timing delay on #order-status banner",
                DefectSeverity.MEDIUM,
                DefectPriority.P2,
                DefectStatus.OPEN,
                tc_order_terms.id,
                None,
                None,
                dev.id,
            ),
            (
                shop,
                "DEMOSHOP-BUG-002",
                "[DEMO] Focus ring subtle on dark modal close button",
                DefectSeverity.LOW,
                DefectPriority.P3,
                DefectStatus.IN_PROGRESS,
                tc_manual.id,
                None,
                None,
                dev.id,
            ),
            (
                api_proj,
                "DEMOAPI-BUG-002",
                "[DEMO] Missing Cache-Control header on /health response",
                DefectSeverity.LOW,
                DefectPriority.P4,
                DefectStatus.RESOLVED,
                tc_api_health.id,
                None,
                None,
                dev.id,
            ),
            (
                shop,
                "DEMOSHOP-BUG-003",
                "[DEMO] Express shipping label truncated on narrow screens",
                DefectSeverity.MEDIUM,
                DefectPriority.P2,
                DefectStatus.RETEST,
                tc_order_ok.id,
                None,
                None,
                tester.id,
            ),
            (
                shop,
                "DEMOSHOP-BUG-004",
                "[DEMO] Legacy redirect loop when trailing slash omitted",
                DefectSeverity.CRITICAL,
                DefectPriority.P1,
                DefectStatus.CLOSED,
                tc_login_ok.id,
                None,
                None,
                dev.id,
            ),
            (
                api_proj,
                "DEMOAPI-BUG-003",
                "[DEMO] Empty JSON body allowed on POST /api/items",
                DefectSeverity.HIGH,
                DefectPriority.P2,
                DefectStatus.REOPENED,
                tc_api_create.id,
                None,
                None,
                dev.id,
            ),
        ]
        for proj, code, title, sev, prio, dstat, tc_id, run_id, res_id, assignee in defect_defs:
            defect = Defect(
                project_id=proj.id,
                code=code,
                title=title,
                description=f"Seeded demonstration defect showcasing Kanban state '{dstat.value}'.",
                steps_to_reproduce="1. Run linked demo case.\n2. Inspect execution output.",
                expected_behavior="Endpoint or UI completes cleanly without unexpected errors.",
                actual_behavior=f"Tracked in lifecycle state '{dstat.value}' for viva walkthrough.",
                severity=sev.value,
                priority=prio.value,
                status=dstat.value,
                test_case_id=tc_id,
                test_run_id=run_id,
                test_result_id=res_id,
                reported_by=tester.id,
                assigned_to=assignee,
            )
            session.add(defect)
            await session.flush()
            session.add(
                DefectComment(
                    defect_id=defect.id,
                    author_id=admin.id,
                    body=f"[DEMO] Triaged to {dstat.value} for Software Engineering viva demo.",
                    created_at=now - timedelta(hours=4),
                )
            )

        # 8. AI Generation Job Audit Record (demo metadata — clearly labeled)
        session.add(
            AIGenerationJob(
                project_id=shop.id,
                user_id=tester.id,
                input_type="user_story",
                source_summary="[DEMO] Shopper email validation before login submission.",
                model_name="gemini-4-hydrogen",
                techniques_json=["equivalence_partitioning", "boundary_value_analysis"],
                scenario_types_json=["positive", "negative", "boundary"],
                status="completed",
                generated_count=2,
                accepted_count=1,
                drafts_json=[
                    {
                        "title": "[DEMO] Empty email field validation (AI draft)",
                        "priority": "low",
                        "category": "functional",
                        "accepted": True,
                    },
                    {
                        "title": "[DEMO] Email length at 255-char boundary",
                        "priority": "medium",
                        "category": "functional",
                        "accepted": False,
                    },
                ],
                created_at=now - timedelta(days=1, hours=3),
            )
        )

        # 9. Report Snapshot matching actual seeded counts
        session.add(
            Report(
                project_id=api_proj.id,
                test_run_id=latest_failed_run.id if latest_failed_run else None,
                code="DEMO-RPT-001",
                title="[DEMO] Pre-Viva QA Execution Summary",
                format=ReportFormat.JSON.value,
                total_cases=total_pass + total_flaky + total_fail,
                passed_count=total_pass,
                flaky_count=total_flaky,
                failed_count=total_fail,
                summary_payload={
                    "demo": True,
                    "note": "Aggregated from seeded [DEMO] TestRun records.",
                    "projects": ["DEMOSHOP", "DEMOAPI"],
                    "open_defects": 6,
                },
                generated_by=admin.id,
                created_at=now - timedelta(minutes=30),
            )
        )

        # 10. Activity Logs
        for mins_ago, actor, action, etype, eid, meta in [
            (180, admin, "project.created", "project", shop.id, {"key": "DEMOSHOP", "demo": True}),
            (
                165,
                admin,
                "project.created",
                "project",
                api_proj.id,
                {"key": "DEMOAPI", "demo": True},
            ),
            (140, tester, "suite.created", "test_suite", auth_suite.id, {"name": auth_suite.name}),
            (
                110,
                tester,
                "test_case.created",
                "test_case",
                tc_login_ok.id,
                {"code": tc_login_ok.code},
            ),
            (
                95,
                tester,
                "test_case.created",
                "test_case",
                tc_order_ok.id,
                {"code": tc_order_ok.code},
            ),
            (70, tester, "ai.generated", "project", shop.id, {"generated": 2, "accepted": 1}),
            (
                55,
                tester,
                "run.completed",
                "test_run",
                latest_failed_run.id if latest_failed_run else None,
                {"failed": 1},
            ),
            (35, admin, "report.generated", "project", api_proj.id, {"code": "DEMO-RPT-001"}),
        ]:
            session.add(
                ActivityLog(
                    user_id=actor.id,
                    action=action,
                    entity_type=etype,
                    entity_id=eid,
                    metadata_json=meta,
                    created_at=now - timedelta(minutes=mins_ago),
                )
            )

        await _seed_demo_viewer(session)
        await _seed_demo_requirements(session)
        await session.commit()
        print("[seed_demo] Successfully seeded [DEMO] users, 2 projects, 4 suites, 12 cases,")
        print("            11 requirements (RTM links), 4 API saved requests, 6 test runs,")
        print(
            "            7 defects (all states), 1 AI job, 1 report snapshot, and 8 activity logs."
        )
        print("[seed_demo] Demo logins:")
        for email, _name, pwd, role in DEMO_USERS:
            print(f"            - {role.value:9s}: {email} / {pwd}")


if __name__ == "__main__":
    try:
        asyncio.run(seed_demo_data())
    finally:
        asyncio.run(dispose_engine())
