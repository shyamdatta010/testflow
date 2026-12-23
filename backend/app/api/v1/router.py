"""Top-level API v1 router aggregating domain endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints.ai import router as ai_router
from app.api.v1.endpoints.analytics_reports import router as analytics_reports_router
from app.api.v1.endpoints.api_testing import router as api_testing_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.defects import router as defects_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.manual_execution import router as manual_execution_router
from app.api.v1.endpoints.projects import router as projects_router
from app.api.v1.endpoints.requirements import router as requirements_router
from app.api.v1.endpoints.runs import router as runs_router
from app.api.v1.endpoints.schedules import router as schedules_router
from app.api.v1.endpoints.suites import router as suites_router
from app.api.v1.endpoints.test_cases import router as test_cases_router
from app.api.v1.endpoints.users import router as users_router
from app.api.v1.endpoints.web_automation import router as web_automation_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(projects_router)
api_router.include_router(requirements_router)
api_router.include_router(suites_router)
api_router.include_router(test_cases_router)
api_router.include_router(runs_router)
api_router.include_router(schedules_router)
api_router.include_router(manual_execution_router)
api_router.include_router(api_testing_router)
api_router.include_router(web_automation_router)
api_router.include_router(defects_router)
api_router.include_router(ai_router)
api_router.include_router(analytics_reports_router)
