"""In-process bounded Server-Sent Events (SSE) broker for live run monitoring (FR-043).

Why SSE over WebSockets:
- Execution telemetry is unidirectional (server -> client); mutations (cancel/retry)
  already use standard authenticated REST POST endpoints.
- Works cleanly over HTTP/1.1 & HTTP/2, through Nginx (`proxy_buffering off`), and
  supports `Authorization: Bearer <token>` via fetch streaming (never secrets in URL).
- Standard `id:` + `Last-Event-ID` header enables deterministic replay after reconnect.
- Decoupled from execution lifecycle: closing a browser tab never stops `execute_run_job`.
"""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from collections import deque
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

DEFAULT_BUFFER_SIZE = 256
DEFAULT_SUBSCRIBER_QUEUE_SIZE = 128
TERMINAL_EVENT_TYPES: frozenset[str] = frozenset(
    {"run.completed", "run.cancelled", "run.interrupted"}
)

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-+/=]{8,}"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(authorization\s*[:=]\s*)[^\s,;\"']+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(api[_-]?key\s*[:=]\s*)[^\s,;\"']+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(password\s*[:=]\s*)[^\s,;\"']+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(secret\s*[:=]\s*)[^\s,;\"']+"), r"\1[REDACTED]"),
    (re.compile(r"AIza[0-9A-Za-z_\-]{20,}"), "[REDACTED_KEY]"),
    (re.compile(r"sk-[A-Za-z0-9_\-]{16,}"), "[REDACTED_KEY]"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "[REDACTED_TOKEN]"),
)


def scrub_sensitive_text(text: str) -> str:
    """Redact credentials, tokens, passwords, and API keys from streamed logs."""
    cleaned = text
    for pattern, replacement in _SECRET_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def scrub_payload(value: Any) -> Any:
    """Recursively sanitize dicts, lists, and strings before publishing to SSE clients."""
    if isinstance(value, str):
        return scrub_sensitive_text(value)
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            key_low = str(k).lower()
            if any(
                s in key_low
                for s in (
                    "password",
                    "secret",
                    "api_key",
                    "apikey",
                    "authorization",
                    "access_token",
                )
            ):
                out[str(k)] = "[REDACTED]"
            else:
                out[str(k)] = scrub_payload(v)
        return out
    if isinstance(value, list):
        return [scrub_payload(item) for item in value]
    return value


@dataclass(frozen=True)
class RunStreamEvent:
    """One sequence-numbered SSE event emitted for a TestRun."""

    seq: int
    event_type: str
    timestamp: str
    data: dict[str, Any]

    def to_sse(self) -> str:
        payload = {
            "seq": self.seq,
            "type": self.event_type,
            "timestamp": self.timestamp,
            **self.data,
        }
        return (
            f"id: {self.seq}\n"
            f"event: {self.event_type}\n"
            f"data: {json.dumps(payload, default=str)}\n\n"
        )


def format_heartbeat() -> str:
    """Format an SSE comment heartbeat keeping proxies and connections alive."""
    return f": heartbeat {datetime.now(UTC).isoformat()}\n\n"


@dataclass
class _RunChannel:
    buffer: deque[RunStreamEvent] = field(default_factory=lambda: deque(maxlen=DEFAULT_BUFFER_SIZE))
    subscribers: set[asyncio.Queue[RunStreamEvent]] = field(default_factory=set)
    next_seq: int = 1
    finished: bool = False


class RunEventBroker:
    """In-memory bounded event broker supporting replay, backpressure & clean unsubscribe."""

    def __init__(
        self,
        *,
        max_buffer_size: int = DEFAULT_BUFFER_SIZE,
        max_queue_size: int = DEFAULT_SUBSCRIBER_QUEUE_SIZE,
    ) -> None:
        self._max_buffer_size = max_buffer_size
        self._max_queue_size = max_queue_size
        self._channels: dict[uuid.UUID, _RunChannel] = {}

    def _get_or_create(self, run_id: uuid.UUID) -> _RunChannel:
        channel = self._channels.get(run_id)
        if channel is None:
            channel = _RunChannel(buffer=deque(maxlen=self._max_buffer_size))
            self._channels[run_id] = channel
        return channel

    def publish(self, run_id: uuid.UUID, event_type: str, data: dict[str, Any]) -> RunStreamEvent:
        """Publish a sanitized event without ever blocking the test runner."""
        channel = self._get_or_create(run_id)
        event = RunStreamEvent(
            seq=channel.next_seq,
            event_type=event_type,
            timestamp=datetime.now(UTC).isoformat(),
            data=scrub_payload(data),
        )
        channel.next_seq += 1
        channel.buffer.append(event)
        if event_type in TERMINAL_EVENT_TYPES:
            channel.finished = True

        # Non-blocking fan-out: drop oldest queued item for slow subscribers.
        for queue in list(channel.subscribers):
            if queue.full():
                with suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            with suppress(asyncio.QueueFull):
                queue.put_nowait(event)
        return event

    def subscribe(
        self, run_id: uuid.UUID, *, last_event_id: int = 0
    ) -> tuple[asyncio.Queue[RunStreamEvent], list[RunStreamEvent], bool]:
        """Register a subscriber and return (queue, missed_replay_events, is_finished)."""
        channel = self._get_or_create(run_id)
        replay = [ev for ev in channel.buffer if ev.seq > last_event_id]
        queue: asyncio.Queue[RunStreamEvent] = asyncio.Queue(maxsize=self._max_queue_size)
        if not channel.finished:
            channel.subscribers.add(queue)
        return queue, replay, channel.finished

    def unsubscribe(self, run_id: uuid.UUID, queue: asyncio.Queue[RunStreamEvent]) -> None:
        """Cleanly detach a disconnected subscriber."""
        channel = self._channels.get(run_id)
        if channel is not None:
            channel.subscribers.discard(queue)

    def clear_run(self, run_id: uuid.UUID) -> None:
        """Remove buffered history for a run (used in cleanup/tests)."""
        self._channels.pop(run_id, None)

    def subscriber_count(self, run_id: uuid.UUID) -> int:
        channel = self._channels.get(run_id)
        return len(channel.subscribers) if channel is not None else 0

    def buffered_events(self, run_id: uuid.UUID) -> list[RunStreamEvent]:
        channel = self._channels.get(run_id)
        return list(channel.buffer) if channel is not None else []


@lru_cache(maxsize=1)
def get_run_event_broker() -> RunEventBroker:
    """Return process-wide singleton RunEventBroker (single-worker architecture)."""
    return RunEventBroker()
