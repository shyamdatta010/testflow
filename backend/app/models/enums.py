"""Domain enum definitions shared across ORM models and Pydantic schemas."""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    """Platform RBAC roles explicitly supported by TestFlow."""

    ADMIN = "admin"
    TESTER = "tester"
    DEVELOPER = "developer"
    VIEWER = "viewer"


class ProjectStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    ARCHIVED = "archived"


class TestCaseType(StrEnum):
    WEB = "web"
    API = "api"
    MANUAL = "manual"


class TestCategory(StrEnum):
    FUNCTIONAL = "functional"
    REGRESSION = "regression"
    SMOKE = "smoke"
    INTEGRATION = "integration"


class ExecutionType(StrEnum):
    MANUAL = "manual"
    AUTOMATED = "automated"


class TestPriority(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TestStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    DEPRECATED = "deprecated"


class TestSource(StrEnum):
    MANUAL = "manual"
    AI_GENERATED = "ai_generated"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    PENDING_MANUAL = "pending_manual"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"


class ResultStatus(StrEnum):
    PASSED = "passed"
    FLAKY = "flaky"
    FAILED = "failed"
    BLOCKED = "blocked"
    SKIPPED = "skipped"
    ERROR = "error"


class ManualSessionStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ManualStepStatus(StrEnum):
    PENDING = "pending"
    PASSED = "passed"
    FAILED = "failed"
    BLOCKED = "blocked"
    SKIPPED = "skipped"


class DefectSeverity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class DefectPriority(StrEnum):
    P1 = "p1"
    P2 = "p2"
    P3 = "p3"
    P4 = "p4"


class DefectStatus(StrEnum):
    NEW = "new"
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    RETEST = "retest"
    CLOSED = "closed"
    REOPENED = "reopened"


class ReportFormat(StrEnum):
    JSON = "json"
    CSV = "csv"
    HTML = "html"
    PDF = "pdf"


class RequirementCategory(StrEnum):
    FUNCTIONAL = "functional"
    NON_FUNCTIONAL = "non_functional"


class RequirementMoscow(StrEnum):
    MUST_HAVE = "must_have"
    SHOULD_HAVE = "should_have"
    COULD_HAVE = "could_have"
    WONT_HAVE = "wont_have"


class RequirementStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    IN_PROGRESS = "in_progress"
    IMPLEMENTED = "implemented"
    DEPRECATED = "deprecated"


class ScheduleTargetType(StrEnum):
    TEST_CASE = "test_case"
    SUITE = "suite"


class ScheduleType(StrEnum):
    ONCE = "once"
    DAILY = "daily"
    WEEKLY = "weekly"
    INTERVAL = "interval"
    CRON = "cron"


class MissedRunPolicy(StrEnum):
    SKIP = "skip"
    RUN_ONCE = "run_once"


class ScheduleTriggerSource(StrEnum):
    SCHEDULED = "scheduled"
    MANUAL = "manual"
    CATCHUP = "catchup"


class ScheduleOutcome(StrEnum):
    TRIGGERED = "triggered"
    SKIPPED_OVERLAP = "skipped_overlap"
    MISSED_SKIPPED = "missed_skipped"
    DISABLED_AFTER_ONCE = "disabled_after_once"
    FAILED_TO_TRIGGER = "failed_to_trigger"
