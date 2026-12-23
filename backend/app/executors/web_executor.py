"""Playwright web test executor supporting predefined validated actions only."""

from __future__ import annotations

import asyncio
import contextlib
import os
import time
from typing import Any

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page, Route, async_playwright

from app.executors.base import (
    ALLOWED_WEB_ACTIONS,
    SUPPORTED_BROWSERS,
    ArtifactPayload,
    ExecutionContext,
    ExecutionOutcome,
    TestExecutor,
)
from app.executors.url_guard import UnsafeTargetURLError, URLGuard
from app.models.testing import TestCase

_BLOCKED_SCHEMES = ("file:", "ftp:", "chrome:", "chrome-extension:", "about:srcdoc", "javascript:")


async def browser_catalog() -> list[dict[str, Any]]:
    async with async_playwright() as p:
        options = []
        for engine, label in [
            (p.chromium, "Chromium"),
            (p.firefox, "Firefox"),
            (p.webkit, "WebKit"),
        ]:
            available = os.path.isfile(engine.executable_path)
            options.append(
                {
                    "id": engine.name,
                    "label": label,
                    "available": available,
                    "note": "Installed"
                    if available
                    else f"Missing {label}. Run python -m playwright install {engine.name}.",
                }
            )
        return options


async def _screenshot(page: Page, limit: int, timeout: int) -> bytes:
    png = await page.screenshot(full_page=True, timeout=timeout)
    if len(png) > limit:
        # Keep valid PNG evidence rather than truncating compressed bytes.
        viewport = page.viewport_size or {"width": 800, "height": 540}
        png = await page.screenshot(
            clip={
                "x": 0,
                "y": 0,
                "width": min(800, viewport["width"]),
                "height": min(540, viewport["height"]),
            },
            timeout=timeout,
        )
    if len(png) > limit:
        raise ValueError("Screenshot exceeds artifact limit.")
    return png


def _expected_text(step: Any) -> str:
    return str(getattr(step, "expected_value", "") or getattr(step, "input_value", "") or "")


class PlaywrightWebExecutor(TestExecutor):
    """Runs predefined browser steps inside an isolated BrowserContext."""

    def supports(self, case_type: str) -> bool:
        return case_type == "web"

    async def execute(
        self,
        test_case: TestCase,
        ctx: ExecutionContext,
        guard: URLGuard,
    ) -> ExecutionOutcome:
        started = time.perf_counter()
        if ctx.browser not in SUPPORTED_BROWSERS:
            return ExecutionOutcome(
                status="error",
                duration_ms=0,
                expected_summary="Supported Playwright engine",
                actual_summary=f"Rejected browser '{ctx.browser}'",
                error_message=(f"Browser '{ctx.browser}' is unsupported."),
            )

        try:
            return await self._execute_steps(test_case, ctx, guard, started)
        except PlaywrightError:
            message = (
                f"Cannot run {ctx.browser}. Check dependencies and display, "
                f"then run python -m playwright install {ctx.browser} on the backend."
            )
            return ExecutionOutcome(
                status="error",
                duration_ms=int((time.perf_counter() - started) * 1000),
                expected_summary="Working browser",
                actual_summary=message,
                error_message=message,
            )

    async def _execute_steps(
        self, test_case: TestCase, ctx: ExecutionContext, guard: URLGuard, started: float
    ) -> ExecutionOutcome:
        steps = sorted(test_case.steps, key=lambda s: s.step_order)
        if not steps:
            return ExecutionOutcome(
                status="skipped",
                duration_ms=0,
                expected_summary=test_case.expected_result or "Executable web steps",
                actual_summary="Skipped — no steps defined.",
            )

        for step in steps:
            if step.action not in ALLOWED_WEB_ACTIONS:
                return ExecutionOutcome(
                    status="error",
                    duration_ms=0,
                    expected_summary="Predefined validated web action",
                    actual_summary=f"Rejected action '{step.action}'",
                    error_message=(
                        f"Step #{step.step_order} action '{step.action}' is not in the "
                        f"approved allowlist."
                    ),
                )

        console_logs: list[str] = []
        blocked_requests: list[str] = []
        step_results: list[dict[str, Any]] = []
        artifacts: list[ArtifactPayload] = []
        default_timeout_ms = ctx.step_timeout_seconds * 1000

        async def _route_guard(route: Route) -> None:
            req_url = route.request.url
            lower = req_url.lower()
            if lower.startswith("data:") or lower.startswith("blob:") or lower == "about:blank":
                await route.continue_()
                return
            if lower.startswith(_BLOCKED_SCHEMES):
                blocked_requests.append(f"Blocked unsafe scheme: {req_url}")
                await route.abort("blockedbyclient")
                return
            try:
                guard.validate(req_url)
            except UnsafeTargetURLError as exc:
                blocked_requests.append(f"Blocked by URLGuard: {req_url} ({exc})")
                await route.abort("blockedbyclient")
                return
            await route.continue_()

        def _append_remaining_skipped(from_index: int, reason: str) -> None:
            for remaining in steps[from_index:]:
                step_results.append(
                    {
                        "step": remaining.step_order,
                        "action": remaining.action,
                        "selector": remaining.selector or "",
                        "input_value": remaining.input_value or "",
                        "expected": _expected_text(remaining),
                        "actual": reason,
                        "status": "skipped",
                        "passed": False,
                        "duration_ms": 0,
                        "timeout_ms": remaining.timeout_ms or default_timeout_ms,
                        "error_message": None,
                        "artifact_id": None,
                    }
                )

        async with async_playwright() as p:
            engine = {"chromium": p.chromium, "webkit": p.webkit, "firefox": p.firefox}[ctx.browser]
            # Use the same full Chromium binary checked by the catalog, even headless.
            browser = await engine.launch(
                headless=ctx.headless, channel="chromium" if ctx.browser == "chromium" else None
            )
            browser_ctx = await browser.new_context(
                viewport={"width": ctx.width, "height": ctx.height},
                accept_downloads=False,
                service_workers="block",
            )
            await browser_ctx.route("**/*", _route_guard)
            page = await browser_ctx.new_page()
            page.set_default_timeout(default_timeout_ms)
            page.on("console", lambda msg: console_logs.append(f"[{msg.type}] {msg.text}"))
            page.on("pageerror", lambda err: console_logs.append(f"[pageerror] {err}"))

            try:
                for idx, step in enumerate(steps):
                    if ctx.cancel_event and ctx.cancel_event.is_set():
                        _append_remaining_skipped(idx, "Skipped due to cancellation")
                        elapsed_ms = int((time.perf_counter() - started) * 1000)
                        return ExecutionOutcome(
                            status="skipped",
                            duration_ms=elapsed_ms,
                            expected_summary="Completed web execution",
                            actual_summary="Cancelled mid-execution",
                            error_message="Execution cancelled by user.",
                            actual_output={
                                "browser": ctx.browser,
                                "final_url": page.url,
                                "viewport": page.viewport_size,
                                "steps": step_results,
                            },
                        )

                    step_timeout_ms = step.timeout_ms or default_timeout_ms
                    step_started = time.perf_counter()
                    try:
                        actual_msg, step_artifact = await self._run_step(
                            page=page,
                            step=step,
                            base_url=ctx.base_url,
                            guard=guard,
                            timeout_ms=step_timeout_ms,
                            enforce_same_origin=ctx.enforce_same_origin,
                            max_artifact_bytes=ctx.max_artifact_bytes,
                        )
                    except UnsafeTargetURLError as exc:
                        step_ms = int((time.perf_counter() - step_started) * 1000)
                        step_results.append(
                            {
                                "step": step.step_order,
                                "action": step.action,
                                "selector": step.selector or "",
                                "input_value": step.input_value or "",
                                "expected": _expected_text(step) or "Safe authorized target URL",
                                "actual": "Blocked by URLGuard",
                                "status": "error",
                                "passed": False,
                                "duration_ms": step_ms,
                                "timeout_ms": step_timeout_ms,
                                "error_message": str(exc),
                                "artifact_id": None,
                            }
                        )
                        _append_remaining_skipped(idx + 1, "Skipped after security block")
                        elapsed_ms = int((time.perf_counter() - started) * 1000)
                        return ExecutionOutcome(
                            status="error",
                            duration_ms=elapsed_ms,
                            expected_summary="Safe HTTP/HTTPS authorized navigation target",
                            actual_summary=f"Blocked at step #{step.step_order} by URLGuard",
                            error_message=str(exc),
                            actual_output={
                                "browser": ctx.browser,
                                "final_url": page.url,
                                "viewport": page.viewport_size,
                                "blocked_requests": blocked_requests,
                                "steps": step_results,
                            },
                        )
                    except Exception as exc:  # noqa: BLE001
                        step_ms = int((time.perf_counter() - step_started) * 1000)
                        err_msg = str(exc)
                        with contextlib.suppress(Exception):
                            png = await _screenshot(
                                page, ctx.max_artifact_bytes, default_timeout_ms
                            )
                            artifacts.append(
                                ArtifactPayload(
                                    artifact_type="screenshot",
                                    filename_suffix=f"_fail_step{step.step_order}.png",
                                    mime_type="image/png",
                                    content=png,
                                    step_order=step.step_order,
                                )
                            )

                        step_results.append(
                            {
                                "step": step.step_order,
                                "action": step.action,
                                "selector": step.selector or "",
                                "input_value": step.input_value or "",
                                "expected": _expected_text(step),
                                "actual": f"Failed: {type(exc).__name__}",
                                "status": "failed",
                                "passed": False,
                                "duration_ms": step_ms,
                                "timeout_ms": step_timeout_ms,
                                "error_message": err_msg,
                                "artifact_id": None,
                            }
                        )
                        _append_remaining_skipped(idx + 1, "Skipped after earlier failure")
                        elapsed_ms = int((time.perf_counter() - started) * 1000)
                        log_lines = (
                            console_logs
                            + blocked_requests
                            + [f"[failure] Step #{step.step_order} {type(exc).__name__}: {err_msg}"]
                        )
                        artifacts.append(
                            ArtifactPayload(
                                artifact_type="console_log",
                                filename_suffix=".log",
                                mime_type="text/plain",
                                content="\n".join(log_lines).encode("utf-8")[
                                    : ctx.max_artifact_bytes
                                ],
                            )
                        )
                        return ExecutionOutcome(
                            status="failed",
                            duration_ms=elapsed_ms,
                            expected_summary=test_case.expected_result or "All web steps pass",
                            actual_summary=(
                                f"Failed at step {step.step_order}: {type(exc).__name__}"
                            ),
                            error_message=err_msg,
                            actual_output={
                                "browser": ctx.browser,
                                "final_url": page.url,
                                "viewport": page.viewport_size,
                                "blocked_requests": blocked_requests,
                                "steps": step_results,
                            },
                            artifacts=artifacts,
                        )

                    step_ms = int((time.perf_counter() - step_started) * 1000)
                    if step_artifact is not None:
                        artifacts.append(step_artifact)
                    step_results.append(
                        {
                            "step": step.step_order,
                            "action": step.action,
                            "selector": step.selector or "",
                            "input_value": step.input_value or "",
                            "expected": _expected_text(step),
                            "actual": actual_msg,
                            "status": "passed",
                            "passed": True,
                            "duration_ms": step_ms,
                            "timeout_ms": step_timeout_ms,
                            "error_message": None,
                            "artifact_id": None,
                        }
                    )

                elapsed_ms = int((time.perf_counter() - started) * 1000)
                if console_logs or blocked_requests:
                    log_text = "\n".join(console_logs + blocked_requests)
                    artifacts.append(
                        ArtifactPayload(
                            artifact_type="console_log",
                            filename_suffix=".log",
                            mime_type="text/plain",
                            content=log_text.encode("utf-8")[: ctx.max_artifact_bytes],
                        )
                    )
                return ExecutionOutcome(
                    status="passed",
                    duration_ms=elapsed_ms,
                    expected_summary=test_case.expected_result or "All web steps pass",
                    actual_summary=(
                        f"Passed {len(step_results)}/{len(steps)} step(s) in {elapsed_ms}ms"
                    ),
                    actual_output={
                        "browser": ctx.browser,
                        "final_url": page.url,
                        "viewport": page.viewport_size,
                        "blocked_requests": blocked_requests,
                        "steps": step_results,
                    },
                    artifacts=artifacts,
                )
            finally:
                for closer in (browser_ctx.close, browser.close):
                    with contextlib.suppress(Exception):
                        await closer()

    async def _run_step(
        self,
        *,
        page: Page,
        step: Any,
        base_url: str,
        guard: URLGuard,
        timeout_ms: int,
        enforce_same_origin: bool,
        max_artifact_bytes: int,
    ) -> tuple[str, ArtifactPayload | None]:
        action = step.action
        selector = (step.selector or "").strip()
        value = step.input_value or ""
        expected = _expected_text(step)

        if action == "goto":
            safe_url = guard.resolve_and_validate(base_url=base_url, raw_path_or_url=value or "/")
            if enforce_same_origin:
                guard.ensure_authorized_origin(base_url=base_url, target_url=safe_url)
            await page.goto(safe_url, wait_until="domcontentloaded", timeout=timeout_ms)
            return f"Navigated to {page.url}", None

        if action == "click":
            await page.locator(selector).first.click(timeout=timeout_ms)
            return f"Clicked '{selector}'", None

        if action == "fill":
            await page.locator(selector).first.fill(value, timeout=timeout_ms)
            return f"Entered text into '{selector}'", None

        if action == "select":
            await page.locator(selector).first.select_option(value, timeout=timeout_ms)
            return f"Selected '{value}' in '{selector}'", None

        if action == "check":
            await page.locator(selector).first.check(timeout=timeout_ms)
            return f"Checked '{selector}'", None

        if action == "uncheck":
            await page.locator(selector).first.uncheck(timeout=timeout_ms)
            return f"Unchecked '{selector}'", None

        if action == "press":
            await page.locator(selector).first.press(value, timeout=timeout_ms)
            return f"Pressed '{value}' on '{selector}'", None

        if action == "wait_for":
            await page.locator(selector).first.wait_for(state="visible", timeout=timeout_ms)
            return f"Element '{selector}' became visible", None

        if action == "assert_visible":
            try:
                await page.locator(selector).first.wait_for(state="visible", timeout=timeout_ms)
            except Exception as exc:  # noqa: BLE001
                raise AssertionError(
                    f"Expected selector '{selector}' to be visible within {timeout_ms}ms."
                ) from exc
            return f"Element '{selector}' is visible", None

        if action == "assert_text":
            deadline = time.perf_counter() + (timeout_ms / 1000)
            locator = page.locator(selector).first
            await locator.wait_for(state="attached", timeout=timeout_ms)
            last_text = ""
            while True:
                last_text = (await locator.inner_text(timeout=timeout_ms)).strip()
                if expected in last_text:
                    return f"Matched text '{expected}' in '{selector}'", None
                if time.perf_counter() >= deadline:
                    raise AssertionError(
                        f"Expected text '{expected}' in '{selector}', actual='{last_text[:200]}'."
                    )
                await asyncio.sleep(0.1)

        if action == "assert_url":
            deadline = time.perf_counter() + (timeout_ms / 1000)
            while True:
                if expected in page.url:
                    return f"URL matched '{expected}' ({page.url})", None
                if time.perf_counter() >= deadline:
                    raise AssertionError(
                        f"Expected URL containing '{expected}', actual='{page.url}'."
                    )
                await asyncio.sleep(0.1)

        if action == "assert_title":
            deadline = time.perf_counter() + (timeout_ms / 1000)
            while True:
                title = await page.title()
                if expected in title:
                    return f"Title matched '{expected}' ({title})", None
                if time.perf_counter() >= deadline:
                    raise AssertionError(
                        f"Expected title containing '{expected}', actual='{title}'."
                    )
                await asyncio.sleep(0.1)

        if action == "screenshot":
            png = await _screenshot(page, max_artifact_bytes, timeout_ms)
            payload = ArtifactPayload(
                artifact_type="screenshot",
                filename_suffix=f"_step{step.step_order}.png",
                mime_type="image/png",
                content=png,
                step_order=step.step_order,
            )
            label = value.strip() or f"step-{step.step_order}"
            return f"Captured screenshot '{label}' ({len(payload.content)} bytes)", payload

        raise AssertionError(f"Unsupported action '{action}'.")
