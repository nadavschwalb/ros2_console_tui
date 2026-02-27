"""Thread-safe ring buffer and shared log entry model."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import threading
from typing import Deque


@dataclass(frozen=True)
class LogEntry:
    """Normalized log payload used by the TUI."""

    timestamp: float
    severity: int
    publisher: str
    message: str
    file_name: str
    function_name: str
    line_number: int


class LogBuffer:
    """Bounded, thread-safe ring buffer for log entries."""

    def __init__(self, max_size: int) -> None:
        if max_size <= 0:
            raise ValueError("buffer size must be greater than zero")
        self._entries: Deque[LogEntry] = deque(maxlen=max_size)
        self._lock = threading.Lock()

    @property
    def max_size(self) -> int:
        """Return configured maximum number of entries."""
        return self._entries.maxlen or 0

    def append(self, entry: LogEntry) -> None:
        """Append one entry, discarding the oldest when full."""
        with self._lock:
            self._entries.append(entry)

    def clear(self) -> None:
        """Remove all entries."""
        with self._lock:
            self._entries.clear()

    def snapshot(self) -> list[LogEntry]:
        """Return a stable copy of current entries."""
        with self._lock:
            return list(self._entries)

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)
