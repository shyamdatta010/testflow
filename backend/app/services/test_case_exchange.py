"""Versioned JSON schema, secret scrubbing, validation & templates for Test Case exchange."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.executors.base import ALLOWED_HTTP_METHODS, ALLOWED_WEB_ACTIONS
from app.executors.http_runner import sanitize_headers
from app.models.enums import (
    ExecutionType,
    TestCaseType,
    TestCategory,
    TestPriority,
    TestStatus,
)
from app.models.testing import TestCase
from app.schemas.testing import TestStepDTO

JSON_SCHEMA_VERSION: Literal["1.0"] = "1.0"
JSON_FORMAT_ID: Literal["testflow.test_cases"] = "testflow.test_cases"
MAX_IMPORT_BYTES = 2 * 1024 * 1024  # 2 MiB hard upload cap
MAX_IMPORT_CASES = 500
MAX_STEPS_PER_CASE = 100

_SENSITIVE_KEY_PARTS = (
    "authorization",
    "auth_config",
    "cookie",
    "password",
    "passwd",
    "secret",
    "api_key",
    "apikey",
    "x-api-key",
    "access_token",
    "refresh_token",
    "bearer",
    "credential",
    "private_key",
)
_INLINE_SECRET_RE = re.compile(
    r"(?i)(bearer\s+[A-Za-z0-9._\-+/=]{8,}|AIza[0-9A-Za-z_\-]{20,}|sk-[A-Za-z0-9_\-]{16,}|ghp_[A-Za-z0-9]{20,})"
)


def _is_sensitive_key(key: str) -> bool:
    low = key.strip().lower()
    if low == "token" or low.endswith("_token"):
        return True
    return any(part in low for part in _SENSITIVE_KEY_PARTS)


def scrub_secrets(value: Any, *, _warnings: list[str] | None = None, _path: str = "") -> Any:
    """Recursively strip/redact credentials, tokens, passwords & headers from configs."""
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            cur_path = f"{_path}.{key_str}" if _path else key_str
            if key_str.lower() == "headers" and isinstance(v, dict):
                str_headers = {str(hk): str(hv) for hk, hv in v.items()}
                sanitized = sanitize_headers(str_headers)
                if _warnings is not None and sanitized != str_headers:
                    _warnings.append(f"Redacted sensitive header(s) at '{cur_path}'.")
                cleaned[key_str] = sanitized
            elif _is_sensitive_key(key_str):
                if _warnings is not None and v not in (None, "", {}, []):
                    _warnings.append(f"Removed sensitive field '{cur_path}'.")
                continue
            else:
                cleaned[key_str] = scrub_secrets(v, _warnings=_warnings, _path=cur_path)
        return cleaned
    if isinstance(value, list):
        return [
            scrub_secrets(item, _warnings=_warnings, _path=f"{_path}[{i}]")
            for i, item in enumerate(value)
        ]
    if isinstance(value, str) and _INLINE_SECRET_RE.search(value):
        if _warnings is not None:
            _warnings.append(f"Redacted inline token pattern at '{_path or 'value'}'.")
        return _INLINE_SECRET_RE.sub("[REDACTED]", value)
    return value


class JsonTestStepDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_order: int = Field(ge=1)
    action: str = Field(min_length=1, max_length=48)
    selector: str = Field(default="", max_length=300)
    input_value: str = Field(default="", max_length=4000)
    expected_value: str = Field(default="", max_length=4000)
    timeout_ms: int | None = Field(default=None, ge=500, le=30000)


class JsonTestCaseDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, max_length=40)
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)
    suite: str = Field(default="", max_length=120)
    type: TestCaseType = TestCaseType.MANUAL
    category: TestCategory = TestCategory.FUNCTIONAL
    execution_type: ExecutionType | None = None
    priority: TestPriority = TestPriority.MEDIUM
    status: TestStatus = TestStatus.ACTIVE
    tags: list[str] = Field(default_factory=list)
    preconditions: str = Field(default="", max_length=4000)
    expected_result: str = Field(default="", max_length=4000)
    request_config: dict[str, Any] | None = None
    steps: list[JsonTestStepDTO] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Title must be at least 2 characters.")
        return cleaned

    @field_validator("steps")
    @classmethod
    def cap_steps(cls, value: list[JsonTestStepDTO]) -> list[JsonTestStepDTO]:
        if len(value) > MAX_STEPS_PER_CASE:
            raise ValueError(f"A test case cannot exceed {MAX_STEPS_PER_CASE} steps.")
        return value


class JsonExportBundle(BaseModel):
    schema_version: Literal["1.0"] = JSON_SCHEMA_VERSION
    format: Literal["testflow.test_cases"] = JSON_FORMAT_ID
    exported_at: str
    scope: Literal["project", "suite", "single", "bulk"]
    source_project_key: str
    source_suite_name: str | None = None
    test_case_count: int
    test_cases: list[JsonTestCaseDTO]


class JsonImportIssue(BaseModel):
    index: int
    title: str = ""
    field: str = ""
    message: str


class JsonImportPreviewItem(BaseModel):
    index: int
    code: str | None = None
    title: str = ""
    suite: str = ""
    type: str = ""
    priority: str = ""
    status: Literal["valid", "duplicate", "invalid"]
    reason: str = ""
    warnings: list[str] = Field(default_factory=list)


class JsonImportPreviewResult(BaseModel):
    schema_version: str = JSON_SCHEMA_VERSION
    total_in_file: int
    valid_count: int
    duplicate_count: int
    invalid_count: int
    warnings: list[str] = Field(default_factory=list)
    errors: list[JsonImportIssue] = Field(default_factory=list)
    items: list[JsonImportPreviewItem] = Field(default_factory=list)


class JsonImportResult(BaseModel):
    schema_version: str = JSON_SCHEMA_VERSION
    atomic: bool
    duplicate_strategy: Literal["skip", "create_new"]
    imported_count: int
    skipped_count: int
    failed_count: int
    warnings: list[str] = Field(default_factory=list)
    errors: list[JsonImportIssue] = Field(default_factory=list)
    created_codes: list[str] = Field(default_factory=list)
    skipped_titles: list[str] = Field(default_factory=list)


class BulkExportRequest(BaseModel):
    test_case_ids: list[str] = Field(min_length=1, max_length=MAX_IMPORT_CASES)


def serialize_case_to_json_dto(case: TestCase, suite_name: str | None) -> JsonTestCaseDTO:
    """Convert an ORM TestCase into a secret-scrubbed versioned export DTO."""
    clean_req = scrub_secrets(case.request_config) if case.request_config is not None else None
    sorted_steps = sorted(case.steps, key=lambda s: s.step_order)
    return JsonTestCaseDTO(
        code=case.code,
        title=case.title,
        description=case.description or "",
        suite=suite_name or "",
        type=TestCaseType(case.type),
        category=TestCategory(case.category),
        execution_type=ExecutionType(case.execution_type),
        priority=TestPriority(case.priority),
        status=TestStatus(case.status),
        tags=list(case.tags or []),
        preconditions=case.preconditions or "",
        expected_result=case.expected_result or "",
        request_config=clean_req,
        steps=[
            JsonTestStepDTO(
                step_order=s.step_order,
                action=s.action,
                selector=s.selector or "",
                input_value=str(scrub_secrets(s.input_value or "")),
                expected_value=s.expected_value or "",
                timeout_ms=s.timeout_ms,
            )
            for s in sorted_steps
        ],
    )


def build_json_export_bundle(
    *,
    scope: Literal["project", "suite", "single", "bulk"],
    project_key: str,
    rows: list[tuple[TestCase, str | None]],
    suite_name: str | None = None,
) -> JsonExportBundle:
    cases = [serialize_case_to_json_dto(c, sname) for c, sname in rows]
    return JsonExportBundle(
        exported_at=datetime.now(UTC).isoformat(),
        scope=scope,
        source_project_key=project_key,
        source_suite_name=suite_name,
        test_case_count=len(cases),
        test_cases=cases,
    )


def _norm_dup_key(suite: str, title: str) -> tuple[str, str]:
    return (suite.strip().lower(), title.strip().lower())


def validate_import_payload(
    *,
    raw_bytes: bytes,
    existing_keys: set[tuple[str, str]],
    existing_codes: set[str],
) -> tuple[
    list[tuple[JsonTestCaseDTO, list[TestStepDTO], dict[str, Any] | None, str]],
    JsonImportPreviewResult,
]:
    """Parse, scrub, validate & detect duplicates for a versioned JSON import file.

    Returns (validated_entries_with_status, preview_result). Never touches DB.
    """
    if len(raw_bytes) > MAX_IMPORT_BYTES:
        raise ValueError(f"Import file exceeds the {MAX_IMPORT_BYTES // (1024 * 1024)} MiB limit.")
    if not raw_bytes.strip():
        raise ValueError("Import file is empty.")

    try:
        parsed = json.loads(raw_bytes.decode("utf-8-sig"))
    except UnicodeDecodeError as exc:
        raise ValueError("Import file must be valid UTF-8 text.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON: {exc.msg} (line {exc.lineno}).") from exc

    if not isinstance(parsed, dict):
        raise ValueError(
            "Root JSON payload must be an object with 'schema_version' and 'test_cases'."
        )

    version = str(parsed.get("schema_version", "")).strip()
    if version != JSON_SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported or missing schema_version '{version}'. Expected '{JSON_SCHEMA_VERSION}'."
        )

    fmt = parsed.get("format")
    if fmt is not None and fmt != JSON_FORMAT_ID:
        raise ValueError(f"Unsupported format '{fmt}'. Expected '{JSON_FORMAT_ID}'.")

    raw_cases = parsed.get("test_cases")
    if not isinstance(raw_cases, list) or len(raw_cases) == 0:
        raise ValueError("'test_cases' must be a non-empty JSON array.")
    if len(raw_cases) > MAX_IMPORT_CASES:
        raise ValueError(f"Import exceeds maximum of {MAX_IMPORT_CASES} test cases per file.")

    errors: list[JsonImportIssue] = []
    global_warnings: list[str] = []
    items: list[JsonImportPreviewItem] = []
    prepared: list[tuple[JsonTestCaseDTO, list[TestStepDTO], dict[str, Any] | None, str]] = []
    seen_keys: set[tuple[str, str]] = set()
    seen_codes: set[str] = set()

    for idx, raw_item in enumerate(raw_cases, start=1):
        if not isinstance(raw_item, dict):
            errors.append(
                JsonImportIssue(index=idx, message="Each test case must be a JSON object.")
            )
            items.append(
                JsonImportPreviewItem(
                    index=idx,
                    status="invalid",
                    reason="Test case entry must be a JSON object.",
                )
            )
            continue

        item_warnings: list[str] = []
        raw_title = str(raw_item.get("title") or "")[:200]
        try:
            dto = JsonTestCaseDTO.model_validate(raw_item)
        except ValidationError as exc:
            first_err = exc.errors()[0]
            loc = ".".join(str(p) for p in first_err.get("loc", ()))
            msg = str(first_err.get("msg", "Invalid test case schema."))
            errors.append(JsonImportIssue(index=idx, title=raw_title, field=loc, message=msg))
            items.append(
                JsonImportPreviewItem(
                    index=idx,
                    title=raw_title,
                    status="invalid",
                    reason=f"{loc}: {msg}" if loc else msg,
                )
            )
            continue

        # Validate web actions strictly against ALLOWED_WEB_ACTIONS
        if dto.type == TestCaseType.WEB:
            bad_actions = [s.action for s in dto.steps if s.action not in ALLOWED_WEB_ACTIONS]
            if bad_actions:
                msg = (
                    f"Unsupported web execution action(s): {', '.join(bad_actions)}. "
                    f"Allowed: {', '.join(sorted(ALLOWED_WEB_ACTIONS))}."
                )
                errors.append(
                    JsonImportIssue(index=idx, title=dto.title, field="steps.action", message=msg)
                )
                items.append(
                    JsonImportPreviewItem(
                        index=idx,
                        code=dto.code,
                        title=dto.title,
                        suite=dto.suite,
                        type=dto.type.value,
                        priority=dto.priority.value,
                        status="invalid",
                        reason=msg,
                    )
                )
                continue

        # Validate API request_config method & timeout bounds + scrub secrets
        clean_req: dict[str, Any] | None = None
        if dto.request_config is not None:
            method_raw = dto.request_config.get("method")
            if method_raw is not None:
                method = str(method_raw).strip().upper()
                if method not in ALLOWED_HTTP_METHODS:
                    msg = (
                        f"Unsupported HTTP method '{method}'. "
                        f"Allowed: {', '.join(sorted(ALLOWED_HTTP_METHODS))}."
                    )
                    errors.append(
                        JsonImportIssue(
                            index=idx,
                            title=dto.title,
                            field="request_config.method",
                            message=msg,
                        )
                    )
                    items.append(
                        JsonImportPreviewItem(
                            index=idx,
                            code=dto.code,
                            title=dto.title,
                            suite=dto.suite,
                            type=dto.type.value,
                            priority=dto.priority.value,
                            status="invalid",
                            reason=msg,
                        )
                    )
                    continue
            timeout_raw = dto.request_config.get("timeout_seconds")
            if timeout_raw is not None:
                try:
                    timeout_val = int(timeout_raw)
                except (TypeError, ValueError):
                    timeout_val = -1
                if not (1 <= timeout_val <= 30):
                    msg = "request_config.timeout_seconds must be an integer between 1 and 30."
                    errors.append(
                        JsonImportIssue(
                            index=idx,
                            title=dto.title,
                            field="request_config.timeout_seconds",
                            message=msg,
                        )
                    )
                    items.append(
                        JsonImportPreviewItem(
                            index=idx,
                            code=dto.code,
                            title=dto.title,
                            suite=dto.suite,
                            type=dto.type.value,
                            priority=dto.priority.value,
                            status="invalid",
                            reason=msg,
                        )
                    )
                    continue
            clean_req = scrub_secrets(
                dto.request_config, _warnings=item_warnings, _path="request_config"
            )
            if method_raw is not None:
                clean_req["method"] = str(method_raw).strip().upper()

        step_dtos = [
            TestStepDTO(
                step_order=s.step_order,
                action=s.action,
                selector=s.selector,
                input_value=str(
                    scrub_secrets(
                        s.input_value,
                        _warnings=item_warnings,
                        _path=f"steps[{s.step_order}].input_value",
                    )
                ),
                expected_value=s.expected_value,
                timeout_ms=s.timeout_ms,
            )
            for s in sorted(dto.steps, key=lambda x: x.step_order)
        ]

        # Duplicate detection (code match or normalized suite+title match, incl. intra-file)
        dup_key = _norm_dup_key(dto.suite, dto.title)
        code_upper = dto.code.strip().upper() if dto.code else ""
        reason = ""
        row_status: Literal["valid", "duplicate", "invalid"] = "valid"
        if code_upper and (code_upper in existing_codes or code_upper in seen_codes):
            row_status = "duplicate"
            reason = f"Duplicate code '{code_upper}'."
        elif dup_key in existing_keys or dup_key in seen_keys:
            row_status = "duplicate"
            reason = f"Duplicate title '{dto.title}' in suite '{dto.suite or 'Ungrouped'}'."

        seen_keys.add(dup_key)
        if code_upper:
            seen_codes.add(code_upper)
        global_warnings.extend(f"[Case #{idx}] {w}" for w in item_warnings)

        items.append(
            JsonImportPreviewItem(
                index=idx,
                code=dto.code,
                title=dto.title,
                suite=dto.suite,
                type=dto.type.value,
                priority=dto.priority.value,
                status=row_status,
                reason=reason,
                warnings=item_warnings,
            )
        )
        prepared.append((dto, step_dtos, clean_req, row_status))

    valid_count = sum(1 for i in items if i.status == "valid")
    dup_count = sum(1 for i in items if i.status == "duplicate")
    invalid_count = sum(1 for i in items if i.status == "invalid")
    preview = JsonImportPreviewResult(
        total_in_file=len(raw_cases),
        valid_count=valid_count,
        duplicate_count=dup_count,
        invalid_count=invalid_count,
        warnings=global_warnings,
        errors=errors,
        items=items,
    )
    return prepared, preview


def build_json_example_template() -> dict[str, Any]:
    """Downloadable versioned JSON example covering manual, API & web automation cases."""
    return {
        "schema_version": JSON_SCHEMA_VERSION,
        "format": JSON_FORMAT_ID,
        "exported_at": datetime.now(UTC).isoformat(),
        "scope": "bulk",
        "source_project_key": "EXAMPLE",
        "source_suite_name": None,
        "test_case_count": 3,
        "test_cases": [
            {
                "title": "[TEMPLATE] Manual accessibility keyboard check",
                "description": (
                    "Verify primary controls are reachable and operable using keyboard only."
                ),
                "suite": "Manual Checks",
                "type": "manual",
                "category": "functional",
                "execution_type": "manual",
                "priority": "medium",
                "status": "draft",
                "tags": ["template", "manual", "a11y"],
                "preconditions": "Application running and user signed in.",
                "expected_result": (
                    "Focus indicator moves logically and Enter triggers primary action."
                ),
                "request_config": None,
                "steps": [
                    {
                        "step_order": 1,
                        "action": "tab_navigation",
                        "selector": "",
                        "input_value": "Press Tab across header and form",
                        "expected_value": "Visible focus outline on every control",
                        "timeout_ms": None,
                    }
                ],
            },
            {
                "title": "[TEMPLATE] Health endpoint returns 200 OK",
                "description": "Validates /health responds within 500 ms with JSON status ok.",
                "suite": "API Smoke Suite",
                "type": "api",
                "category": "smoke",
                "execution_type": "automated",
                "priority": "critical",
                "status": "active",
                "tags": ["template", "api", "smoke"],
                "preconditions": "Target API running; secrets excluded from templates.",
                "expected_result": "HTTP 200 with content-type application/json.",
                "request_config": {
                    "method": "GET",
                    "path": "/health",
                    "params": {},
                    "headers": {"Accept": "application/json"},
                    "body": None,
                    "timeout_seconds": 10,
                    "assertions": [
                        {"type": "status_code", "expected": 200},
                        {"type": "response_time_ms", "expected": 500},
                        {"type": "content_type", "expected": "application/json"},
                    ],
                },
                "steps": [],
            },
            {
                "title": "[TEMPLATE] Login page renders sign-in form",
                "description": (
                    "Loads /login in headless Chromium and asserts visible submit button."
                ),
                "suite": "Web Smoke Suite",
                "type": "web",
                "category": "regression",
                "execution_type": "automated",
                "priority": "high",
                "status": "active",
                "tags": ["template", "web", "auth"],
                "preconditions": "Authorized origin configured as project base_url.",
                "expected_result": "Sign-in form and submit button are visible.",
                "request_config": None,
                "steps": [
                    {
                        "step_order": 1,
                        "action": "goto",
                        "selector": "",
                        "input_value": "/login",
                        "expected_value": "",
                        "timeout_ms": 10000,
                    },
                    {
                        "step_order": 2,
                        "action": "assert_visible",
                        "selector": "button[type='submit']",
                        "input_value": "",
                        "expected_value": "",
                        "timeout_ms": 5000,
                    },
                ],
            },
        ],
    }


CSV_EXAMPLE_TEMPLATE = (
    "code,title,suite,type,category,execution_type,priority,status,"
    "tags,preconditions,expected_result,steps\n"
    ',"[TEMPLATE] Manual keyboard check",Manual Checks,manual,functional,manual,'
    'medium,draft,"template,a11y","User logged in","Focus moves logically",'
    '"tab_navigation::Press Tab:Visible focus outline"\n'
    ',"[TEMPLATE] Login button visible",Web Smoke Suite,web,smoke,automated,'
    'high,active,"template,web","App running","Submit button visible",'
    "\"goto::/login: | assert_visible:button[type='submit']::\"\n"
)
