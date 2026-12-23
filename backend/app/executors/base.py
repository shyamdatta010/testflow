"""Strategy interface and shared data structures for TestFlow executors."""

from __future__ import annotations

import asyncio
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.models.testing import TestCase

ALLOWED_WEB_ACTIONS: frozenset[str] = frozenset(
    {
        "goto",
        "click",
        "fill",
        "select",
        "check",
        "uncheck",
        "press",
        "wait_for",
        "assert_visible",
        "assert_text",
        "assert_url",
        "assert_title",
        "screenshot",
    }
)

SUPPORTED_BROWSERS: frozenset[str] = frozenset({"chromium", "firefox", "webkit"})

ALLOWED_HTTP_METHODS: frozenset[str] = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"})


@dataclass
class ArtifactPayload:
    artifact_type: str  # screenshot | console_log | api_response
    filename_suffix: str
    mime_type: str
    content: bytes
    step_order: int | None = None


@dataclass
class ExecutionOutcome:
    status: str  # passed | failed | skipped | error
    duration_ms: int
    expected_summary: str
    actual_summary: str
    error_message: str | None = None
    actual_output: dict[str, Any] = field(default_factory=dict)
    artifacts: list[ArtifactPayload] = field(default_factory=list)


@dataclass
class ExecutionContext:
    run_id: uuid.UUID
    result_id: uuid.UUID
    base_url: str
    storage_dir: Path
    step_timeout_seconds: int = 30
    headless: bool = True
    browser: str = "chromium"
    enforce_same_origin: bool = True
    max_artifact_bytes: int = 2 * 1024 * 1024  # 2 MiB cap per artifact
    cancel_event: asyncio.Event | None = None
    width: int = 1280
    height: int = 720


class TestExecutor(ABC):
    """Open/Closed Strategy interface implemented by API and Web executors."""

    @abstractmethod
    def supports(self, case_type: str) -> bool:
        """Return True if this executor can run the given test case type."""

    @abstractmethod
    async def execute(
        self, test_case: TestCase, ctx: ExecutionContext, guard: Any
    ) -> ExecutionOutcome:
        """Execute a single validated test case safely and return its outcome."""
