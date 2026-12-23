"""Deterministic, zero-dependency schedule calculator, cron validator & timezone resolver."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Curated fallback table for Windows hosts missing the optional 'tzdata' package.
# On Linux/Docker/macOS or when tzdata is installed, ZoneInfo() is used first (DST-aware).
COMMON_TIMEZONES: tuple[str, ...] = (
    "UTC",
    "Asia/Kolkata",
    "Asia/Dubai",
    "Asia/Singapore",
    "Asia/Tokyo",
    "Asia/Shanghai",
    "Europe/London",
    "Europe/Berlin",
    "Europe/Paris",
    "America/New_York",
    "America/Chicago",
    "America/Denver",
    "America/Los_Angeles",
    "America/Sao_Paulo",
    "Australia/Sydney",
    "Pacific/Auckland",
)

_FALLBACK_OFFSETS_MINUTES: dict[str, int] = {
    "UTC": 0,
    "Etc/UTC": 0,
    "GMT": 0,
    "Asia/Kolkata": 330,
    "Asia/Calcutta": 330,
    "Asia/Dubai": 240,
    "Asia/Singapore": 480,
    "Asia/Tokyo": 540,
    "Asia/Shanghai": 480,
    "Europe/London": 0,
    "Europe/Berlin": 60,
    "Europe/Paris": 60,
    "America/New_York": -300,
    "America/Chicago": -360,
    "America/Denver": -420,
    "America/Los_Angeles": -480,
    "America/Sao_Paulo": -180,
    "Australia/Sydney": 600,
    "Pacific/Auckland": 720,
}

_UTC_OFFSET_RE = re.compile(r"^UTC([+-])(\d{2}):(\d{2})$")
_TIME_OF_DAY_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def resolve_timezone(tz_name: str) -> tzinfo:
    """Resolve an IANA timezone name or UTC±HH:MM offset, raising ValueError if invalid."""
    cleaned = tz_name.strip()
    if not cleaned:
        raise ValueError("Timezone name cannot be empty.")
    if cleaned.upper() in {"UTC", "GMT", "Z"}:
        return UTC

    try:
        return ZoneInfo(cleaned)
    except ZoneInfoNotFoundError:
        pass

    if cleaned in _FALLBACK_OFFSETS_MINUTES:
        return timezone(timedelta(minutes=_FALLBACK_OFFSETS_MINUTES[cleaned]), name=cleaned)

    match = _UTC_OFFSET_RE.match(cleaned)
    if match:
        sign = 1 if match.group(1) == "+" else -1
        hours, minutes = int(match.group(2)), int(match.group(3))
        if hours > 14 or minutes >= 60 or (hours == 14 and minutes > 0):
            raise ValueError(f"UTC offset out of range: '{cleaned}'.")
        return timezone(timedelta(hours=hours, minutes=minutes) * sign, name=cleaned)

    raise ValueError(f"Unsupported or unknown timezone '{cleaned}'.")


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive or aware datetime values to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def parse_time_of_day(value: str) -> tuple[int, int]:
    """Validate HH:MM (24-hour clock) and return (hour, minute)."""
    cleaned = value.strip()
    match = _TIME_OF_DAY_RE.match(cleaned)
    if not match:
        raise ValueError("time_of_day must be formatted as 24-hour HH:MM (e.g. '09:30').")
    return int(match.group(1)), int(match.group(2))


def _parse_cron_field(token: str, min_val: int, max_val: int, field_name: str) -> frozenset[int]:
    """Parse one standard 5-field cron token into a sorted set of matching integers."""
    if not token:
        raise ValueError(f"Empty cron {field_name} field.")

    values: set[int] = set()
    for part in token.split(","):
        if not part:
            raise ValueError(f"Invalid list syntax in cron {field_name} field: '{token}'.")
        step = 1
        base = part
        if "/" in part:
            pieces = part.split("/")
            if len(pieces) != 2 or not pieces[1].isdigit():
                raise ValueError(f"Invalid step syntax in cron {field_name}: '{part}'.")
            base, step_str = pieces
            step = int(step_str)
            if step < 1:
                raise ValueError(f"Cron step must be >= 1 in {field_name}: '{part}'.")

        if base == "*":
            start, end = min_val, max_val
        elif "-" in base:
            bounds = base.split("-")
            if len(bounds) != 2 or not bounds[0].isdigit() or not bounds[1].isdigit():
                raise ValueError(f"Invalid range syntax in cron {field_name}: '{part}'.")
            start, end = int(bounds[0]), int(bounds[1])
            if start > end:
                raise ValueError(f"Cron range start > end in {field_name}: '{part}'.")
        elif base.isdigit():
            val = int(base)
            start = val
            end = max_val if "/" in part else val
        else:
            raise ValueError(f"Invalid token in cron {field_name}: '{part}'.")

        if start < min_val or end > max_val:
            raise ValueError(
                f"Value out of bounds in cron {field_name} ({min_val}..{max_val}): '{part}'."
            )
        values.update(range(start, end + 1, step))

    if not values:
        raise ValueError(f"Cron {field_name} matched no values.")
    return frozenset(values)


@dataclass(frozen=True)
class ParsedCron:
    """Validated 5-field cron expression (minute hour dom month dow; dow 0/7=Sun..6=Sat)."""

    expression: str
    minutes: frozenset[int]
    hours: frozenset[int]
    days_of_month: frozenset[int]
    months: frozenset[int]
    days_of_week: frozenset[int]  # normalized to Python weekday: 0=Mon .. 6=Sun
    dom_wildcard: bool
    dow_wildcard: bool

    def matches(self, local_dt: datetime) -> bool:
        if local_dt.month not in self.months:
            return False
        if local_dt.hour not in self.hours or local_dt.minute not in self.minutes:
            return False
        dom_match = local_dt.day in self.days_of_month
        dow_match = local_dt.weekday() in self.days_of_week
        if self.dom_wildcard and self.dow_wildcard:
            return True
        if self.dom_wildcard:
            return dow_match
        if self.dow_wildcard:
            return dom_match
        # Standard Vixie cron semantics: when both DOM & DOW are restricted, match either.
        return dom_match or dow_match


def parse_cron(expression: str) -> ParsedCron:
    """Validate a standard 5-field cron expression."""
    cleaned = " ".join(expression.strip().split())
    parts = cleaned.split(" ")
    if len(parts) != 5:
        raise ValueError(
            "Cron expression must have exactly 5 fields: 'minute hour day month weekday'."
        )
    min_tok, hr_tok, dom_tok, mon_tok, dow_tok = parts
    minutes = _parse_cron_field(min_tok, 0, 59, "minute")
    hours = _parse_cron_field(hr_tok, 0, 23, "hour")
    dom = _parse_cron_field(dom_tok, 1, 31, "day_of_month")
    months = _parse_cron_field(mon_tok, 1, 12, "month")
    raw_dow = _parse_cron_field(dow_tok, 0, 7, "day_of_week")

    # Convert cron DOW (0=Sun, 1=Mon..6=Sat, 7=Sun) -> Python weekday() (0=Mon..6=Sun)
    py_dow = frozenset((d - 1) % 7 for d in raw_dow)
    return ParsedCron(
        expression=cleaned,
        minutes=minutes,
        hours=hours,
        days_of_month=dom,
        months=months,
        days_of_week=py_dow,
        dom_wildcard=dom_tok == "*",
        dow_wildcard=dow_tok == "*",
    )


def compute_next_cron_run(expression: str, after_utc: datetime, tz_name: str) -> datetime:
    """Compute next cron occurrence strictly after after_utc in the given timezone."""
    cron = parse_cron(expression)
    tz = resolve_timezone(tz_name)
    start_local = ensure_utc(after_utc).astimezone(tz)
    candidate = (start_local + timedelta(minutes=1)).replace(second=0, microsecond=0)
    limit = candidate + timedelta(days=366)

    while candidate <= limit:
        if candidate.month not in cron.months:
            next_month = candidate.month + 1
            next_year = candidate.year
            if next_month > 12:
                next_month = 1
                next_year += 1
            candidate = candidate.replace(year=next_year, month=next_month, day=1, hour=0, minute=0)
            continue

        day_ok = (
            True
            if (cron.dom_wildcard and cron.dow_wildcard)
            else (
                (candidate.weekday() in cron.days_of_week)
                if cron.dom_wildcard
                else (
                    (candidate.day in cron.days_of_month)
                    if cron.dow_wildcard
                    else (
                        candidate.day in cron.days_of_month
                        or candidate.weekday() in cron.days_of_week
                    )
                )
            )
        )
        if not day_ok:
            candidate = (candidate + timedelta(days=1)).replace(hour=0, minute=0)
            continue

        if candidate.hour not in cron.hours:
            candidate = (candidate + timedelta(hours=1)).replace(minute=0)
            continue

        if candidate.minute in cron.minutes:
            return candidate.astimezone(UTC)

        candidate += timedelta(minutes=1)

    raise ValueError(f"Cron expression '{expression}' has no matching run within 366 days.")


def compute_next_run(
    *,
    schedule_type: str,
    after_utc: datetime,
    timezone_name: str = "UTC",
    run_at: datetime | None = None,
    time_of_day: str | None = None,
    days_of_week: list[int] | None = None,
    interval_minutes: int | None = None,
    cron_expression: str | None = None,
) -> datetime | None:
    """Compute the next scheduled UTC execution timestamp strictly after after_utc."""
    ref_utc = ensure_utc(after_utc)
    tz = resolve_timezone(timezone_name)

    if schedule_type == "once":
        if run_at is None:
            raise ValueError("One-time schedule requires run_at.")
        target = ensure_utc(run_at)
        return target if target > ref_utc else None

    if schedule_type == "interval":
        if interval_minutes is None or interval_minutes < 5 or interval_minutes > 43200:
            raise ValueError("interval_minutes must be between 5 and 43200 (30 days).")
        base = ref_utc.replace(second=0, microsecond=0)
        return base + timedelta(minutes=interval_minutes)

    if schedule_type == "daily":
        if not time_of_day:
            raise ValueError("Daily schedule requires time_of_day (HH:MM).")
        hour, minute = parse_time_of_day(time_of_day)
        local_ref = ref_utc.astimezone(tz)
        candidate = datetime.combine(local_ref.date(), time(hour, minute), tzinfo=tz)
        if candidate.astimezone(UTC) <= ref_utc:
            candidate = datetime.combine(
                local_ref.date() + timedelta(days=1), time(hour, minute), tzinfo=tz
            )
        return candidate.astimezone(UTC)

    if schedule_type == "weekly":
        if not time_of_day:
            raise ValueError("Weekly schedule requires time_of_day (HH:MM).")
        valid_days = sorted({d for d in (days_of_week or []) if 0 <= d <= 6})
        if not valid_days:
            raise ValueError("Weekly schedule requires at least one day_of_week (0=Mon..6=Sun).")
        hour, minute = parse_time_of_day(time_of_day)
        local_ref = ref_utc.astimezone(tz)
        for offset in range(0, 8):
            day_date = local_ref.date() + timedelta(days=offset)
            if day_date.weekday() not in valid_days:
                continue
            candidate = datetime.combine(day_date, time(hour, minute), tzinfo=tz)
            if candidate.astimezone(UTC) > ref_utc:
                return candidate.astimezone(UTC)
        raise ValueError("Could not compute next weekly execution timestamp.")

    if schedule_type == "cron":
        if not cron_expression:
            raise ValueError("Cron schedule requires cron_expression.")
        return compute_next_cron_run(cron_expression, ref_utc, timezone_name)

    raise ValueError(f"Unsupported schedule_type '{schedule_type}'.")


def classify_due_state(
    *,
    next_run_at: datetime,
    now_utc: datetime,
    grace_period_minutes: int,
) -> tuple[bool, bool]:
    """Return (is_due, is_missed) for a schedule's next_run_at relative to now_utc."""
    target = ensure_utc(next_run_at)
    now = ensure_utc(now_utc)
    if target > now:
        return (False, False)
    delay = now - target
    return (True, delay > timedelta(minutes=grace_period_minutes))
