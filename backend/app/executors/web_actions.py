"""Low-code Playwright action catalog and validation helpers."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Any

from app.executors.base import ALLOWED_WEB_ACTIONS
from app.executors.url_guard import UnsafeTargetURLError, URLGuard


@dataclass(frozen=True)
class WebActionSpec:
    id: str
    label: str
    category: str  # navigation | interaction | assertion | utility
    description: str
    requires_selector: bool
    requires_input: bool
    requires_expected: bool
    selector_placeholder: str = ""
    input_placeholder: str = ""
    expected_placeholder: str = ""


WEB_ACTION_CATALOG: tuple[WebActionSpec, ...] = (
    WebActionSpec(
        id="goto",
        label="Navigate to URL",
        category="navigation",
        description="Open a relative path or URL on the authorized project origin.",
        requires_selector=False,
        requires_input=True,
        requires_expected=False,
        input_placeholder="/playground",
    ),
    WebActionSpec(
        id="click",
        label="Click Element",
        category="interaction",
        description="Click a button, link, or interactive element.",
        requires_selector=True,
        requires_input=False,
        requires_expected=False,
        selector_placeholder="#place-order or button[type='submit']",
    ),
    WebActionSpec(
        id="fill",
        label="Enter Text",
        category="interaction",
        description="Clear an input field and type text into it.",
        requires_selector=True,
        requires_input=True,
        requires_expected=False,
        selector_placeholder="input[name='email']",
        input_placeholder="demo@testflow.org",
    ),
    WebActionSpec(
        id="select",
        label="Select Dropdown Option",
        category="interaction",
        description="Choose an option in a <select> dropdown by value or label.",
        requires_selector=True,
        requires_input=True,
        requires_expected=False,
        selector_placeholder="#shipping-method",
        input_placeholder="express",
    ),
    WebActionSpec(
        id="check",
        label="Check Checkbox",
        category="interaction",
        description="Ensure a checkbox or radio input is checked.",
        requires_selector=True,
        requires_input=False,
        requires_expected=False,
        selector_placeholder="#accept-terms",
    ),
    WebActionSpec(
        id="uncheck",
        label="Uncheck Checkbox",
        category="interaction",
        description="Ensure a checkbox input is unchecked.",
        requires_selector=True,
        requires_input=False,
        requires_expected=False,
        selector_placeholder="#accept-terms",
    ),
    WebActionSpec(
        id="press",
        label="Press Key",
        category="interaction",
        description="Send a keyboard key (e.g. Enter, Escape, Tab) to an element.",
        requires_selector=True,
        requires_input=True,
        requires_expected=False,
        selector_placeholder="input[name='search']",
        input_placeholder="Enter",
    ),
    WebActionSpec(
        id="wait_for",
        label="Wait for Element",
        category="utility",
        description="Pause until the target element becomes visible.",
        requires_selector=True,
        requires_input=False,
        requires_expected=False,
        selector_placeholder="#order-status",
    ),
    WebActionSpec(
        id="assert_text",
        label="Verify Text",
        category="assertion",
        description="Verify that an element contains the expected text.",
        requires_selector=True,
        requires_input=False,
        requires_expected=True,
        selector_placeholder="#order-status",
        expected_placeholder="Order confirmed",
    ),
    WebActionSpec(
        id="assert_title",
        label="Verify Page Title",
        category="assertion",
        description="Verify that the document <title> contains the expected text.",
        requires_selector=False,
        requires_input=False,
        requires_expected=True,
        expected_placeholder="Demo Shop Playground",
    ),
    WebActionSpec(
        id="assert_visible",
        label="Verify Element Visibility",
        category="assertion",
        description="Verify that the target element is visible on screen.",
        requires_selector=True,
        requires_input=False,
        requires_expected=False,
        selector_placeholder="#order-status",
    ),
    WebActionSpec(
        id="assert_url",
        label="Verify Current URL",
        category="assertion",
        description="Verify that the active browser URL contains the expected text.",
        requires_selector=False,
        requires_input=False,
        requires_expected=True,
        expected_placeholder="/playground/summary",
    ),
    WebActionSpec(
        id="screenshot",
        label="Capture Screenshot",
        category="utility",
        description="Save a full-page PNG screenshot artifact at this step.",
        requires_selector=False,
        requires_input=False,
        requires_expected=False,
        input_placeholder="Optional label (e.g. after-login)",
    ),
)

_ACTION_MAP: dict[str, WebActionSpec] = {spec.id: spec for spec in WEB_ACTION_CATALOG}

SUPPORTED_BROWSER_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "id": "chromium",
        "label": "Chromium",
        "available": True,
        "note": "Default isolated engine (headless or headed).",
    },
    {
        "id": "firefox",
        "label": "Firefox",
        "available": False,
        "note": "Planned after core Chromium stabilization.",
    },
    {
        "id": "webkit",
        "label": "WebKit",
        "available": False,
        "note": "Planned after core Chromium stabilization.",
    },
)


def serialize_action_catalog() -> list[dict[str, Any]]:
    return [asdict(spec) for spec in WEB_ACTION_CATALOG]


def validate_web_steps(
    steps: Sequence[Any],
    *,
    base_url: str,
    guard: URLGuard,
    enforce_same_origin: bool = True,
) -> list[dict[str, Any]]:
    """Validate low-code Playwright steps and return a list of structured issues."""
    issues: list[dict[str, Any]] = []
    if not steps:
        issues.append({"step_order": 0, "field": "steps", "message": "Add at least one step."})
        return issues

    for idx, step in enumerate(steps, start=1):
        order = int(getattr(step, "step_order", idx) or idx)
        action = str(getattr(step, "action", "") or "").strip()
        selector = str(getattr(step, "selector", "") or "").strip()
        input_value = str(getattr(step, "input_value", "") or "").strip()
        expected_value = str(getattr(step, "expected_value", "") or "").strip()
        timeout_ms = getattr(step, "timeout_ms", None)

        if action not in ALLOWED_WEB_ACTIONS:
            issues.append(
                {
                    "step_order": order,
                    "field": "action",
                    "message": f"Unsupported action '{action}'.",
                }
            )
            continue

        spec = _ACTION_MAP[action]
        if spec.requires_selector and not selector:
            issues.append(
                {
                    "step_order": order,
                    "field": "selector",
                    "message": f"Action '{spec.label}' requires a CSS/data-testid selector.",
                }
            )
        if spec.requires_input and not input_value:
            issues.append(
                {
                    "step_order": order,
                    "field": "input_value",
                    "message": f"Action '{spec.label}' requires an input value.",
                }
            )
        if spec.requires_expected and not (expected_value or input_value):
            issues.append(
                {
                    "step_order": order,
                    "field": "expected_value",
                    "message": f"Action '{spec.label}' requires an expected result value.",
                }
            )
        if timeout_ms is not None and not (500 <= int(timeout_ms) <= 30000):
            issues.append(
                {
                    "step_order": order,
                    "field": "timeout_ms",
                    "message": "Step timeout must be between 500 ms and 30,000 ms.",
                }
            )
        if action == "goto" and input_value:
            try:
                resolved = guard.resolve_and_validate(
                    base_url=base_url,
                    raw_path_or_url=input_value,
                )
                if enforce_same_origin:
                    guard.ensure_authorized_origin(base_url=base_url, target_url=resolved)
            except UnsafeTargetURLError as exc:
                issues.append(
                    {
                        "step_order": order,
                        "field": "input_value",
                        "message": str(exc),
                    }
                )
    return issues

