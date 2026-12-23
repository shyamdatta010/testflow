"""Export all ORM models so Alembic metadata discovers every table."""

from app.models.ai_job import AIGenerationJob
from app.models.api_testing import ApiCollection, ApiRequestHistory, ApiSavedRequest
from app.models.base import Base
from app.models.defect import Defect, DefectAttachment, DefectComment
from app.models.execution import Artifact, TestResult, TestRun
from app.models.manual_execution import (
    ManualEvidenceAttachment,
    ManualExecutionSession,
    ManualStepResult,
)
from app.models.project import Project, ProjectMember
from app.models.report import ActivityLog, Report
from app.models.requirement import Requirement, RequirementTestCaseLink
from app.models.schedule import ScheduleExecutionLog, TestSchedule
from app.models.testing import TestCase, TestStep, TestSuite
from app.models.user import RefreshToken, User

__all__ = [
    "AIGenerationJob",
    "ActivityLog",
    "ApiCollection",
    "ApiRequestHistory",
    "ApiSavedRequest",
    "Artifact",
    "Base",
    "Defect",
    "DefectAttachment",
    "DefectComment",
    "ManualEvidenceAttachment",
    "ManualExecutionSession",
    "ManualStepResult",
    "Project",
    "ProjectMember",
    "RefreshToken",
    "Report",
    "Requirement",
    "RequirementTestCaseLink",
    "ScheduleExecutionLog",
    "TestCase",
    "TestResult",
    "TestRun",
    "TestSchedule",
    "TestStep",
    "TestSuite",
    "User",
]
