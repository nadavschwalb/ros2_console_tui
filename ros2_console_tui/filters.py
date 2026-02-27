"""Composable filtering for log entries."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import re

from rcl_interfaces.msg import Log

from .buffer import LogEntry


SEVERITY_BY_NAME = {
    "DEBUG": Log.DEBUG,
    "INFO": Log.INFO,
    "WARN": Log.WARN,
    "WARNING": Log.WARN,
    "ERROR": Log.ERROR,
    "FATAL": Log.FATAL,
}

SEVERITY_LABELS = {
    Log.DEBUG: "DEBUG",
    Log.INFO: "INFO",
    Log.WARN: "WARN",
    Log.ERROR: "ERROR",
    Log.FATAL: "FATAL",
}

LOCAL_TIME_PATTERN = re.compile(
    r"^\s*(\d{1,2})(?::(\d{1,2}))?(?::(\d{1,2})(?:\.(\d{1,6}))?)?\s*$"
)


def parse_severity(value: str) -> int:
    """Parse severity text into ROS2 severity constant."""
    normalized = value.strip().upper()
    if normalized not in SEVERITY_BY_NAME:
        allowed = ", ".join(sorted(set(SEVERITY_BY_NAME.keys())))
        raise ValueError(
            f"invalid severity '{value}', expected one of: {allowed}"
        )
    return SEVERITY_BY_NAME[normalized]


def parse_time_filter_bound(value: str) -> float:
    """Parse a time filter bound from local time-of-day or epoch seconds.

    Accepted local formats:
    - HH
    - HH:MM
    - HH:MM:SS
    - HH:MM:SS.ss
    """
    text = value.strip()
    if not text:
        raise ValueError("empty time value")

    match = LOCAL_TIME_PATTERN.match(text)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        second = int(match.group(3) or 0)
        fraction_text = match.group(4) or ""
        microsecond = int(fraction_text.ljust(6, "0")) if fraction_text else 0
        if hour > 23:
            raise ValueError("hour must be in range 0..23")
        if minute > 59:
            raise ValueError("minute must be in range 0..59")
        if second > 59:
            raise ValueError("second must be in range 0..59")
        now_local = datetime.now().astimezone()
        local_dt = now_local.replace(
            hour=hour,
            minute=minute,
            second=second,
            microsecond=microsecond,
        )
        return local_dt.timestamp()

    try:
        return float(text)
    except ValueError as exc:
        raise ValueError(
            "expected local time HH[:MM[:SS[.ss]]] or epoch seconds"
        ) from exc


@dataclass
class LogFilters:
    """Independent and composable log filters."""

    min_severity: int = Log.DEBUG
    publishers: set[str] = field(default_factory=set)
    time_start: float | None = None
    time_end: float | None = None
    _regex_text: str = ""
    _regex: re.Pattern[str] | None = field(
        default=None,
        init=False,
        repr=False,
    )

    @property
    def regex_text(self) -> str:
        """Return current regex source text."""
        return self._regex_text

    def toggle_publisher(self, publisher: str) -> None:
        """Toggle a publisher in the persistent publisher filter set."""
        normalized = publisher.strip()
        if not normalized:
            return
        if normalized in self.publishers:
            self.publishers.remove(normalized)
        else:
            self.publishers.add(normalized)

    def active_publishers(self) -> set[str]:
        return set(self.publishers)

    def set_regex(self, regex_text: str) -> None:
        """Set regex filter. Empty value clears regex filter."""
        regex_text = regex_text.strip()
        if not regex_text:
            self._regex_text = ""
            self._regex = None
            return
        try:
            self._regex = re.compile(regex_text)
        except re.error as exc:
            raise ValueError(f"invalid regex: {regex_text}") from exc
        self._regex_text = regex_text

    def apply(self, entries: list[LogEntry]) -> list[LogEntry]:
        """Apply all active filters using defined ordering."""
        filtered = entries
        if self.time_start is not None:
            filtered = [e for e in filtered if e.timestamp >= self.time_start]
        if self.time_end is not None:
            filtered = [e for e in filtered if e.timestamp <= self.time_end]
        filtered = [e for e in filtered if e.severity >= self.min_severity]
        active_publishers = {publisher.lower() for publisher in self.active_publishers()}
        if active_publishers:
            filtered = [
                e
                for e in filtered
                if e.publisher.lower() in active_publishers
            ]
        if self._regex is not None:
            filtered = [e for e in filtered if self._regex.search(e.message)]
        return filtered

    def summary(self) -> str:
        """Return a compact filter status string for the UI."""
        severity = SEVERITY_LABELS.get(
            self.min_severity,
            str(self.min_severity),
        )
        regex = self._regex_text if self._regex_text else "-"
        active_publishers = sorted(self.active_publishers())
        if not active_publishers:
            publisher = "-"
        elif len(active_publishers) <= 3:
            publisher = ",".join(active_publishers)
        else:
            publisher = f"{','.join(active_publishers[:3])}+{len(active_publishers) - 3}"
        start = (
            f"{self.time_start:.3f}"
            if self.time_start is not None
            else "-"
        )
        end = f"{self.time_end:.3f}" if self.time_end is not None else "-"
        return (
            f"sev>={severity} pub={publisher} regex={regex} "
            f"time=[{start},{end}]"
        )
