"""Controllable clocks for reproducible simulation."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from datetime import UTC, datetime, timedelta


class Clock(ABC):
    """Abstract clock used by sensors and the simulation engine."""

    @abstractmethod
    def now(self) -> datetime:
        """Return the current time (timezone-aware UTC preferred)."""

    def advance(self, seconds: float) -> None:  # noqa: B027
        """Advance time by the given number of seconds (no-op for real clocks)."""


class RealClock(Clock):
    """Wall-clock time (production / interactive use)."""

    def now(self) -> datetime:
        return datetime.now(UTC)


class SimulatedClock(Clock):
    """Deterministic clock that can be advanced by the simulation engine."""

    def __init__(self, start: datetime | None = None) -> None:
        if start is None:
            start = datetime(2026, 1, 1, tzinfo=UTC)
        if start.tzinfo is None:
            raise ValueError("SimulatedClock requires a timezone-aware datetime.")
        self._current = start

    def now(self) -> datetime:
        return self._current

    def advance(self, seconds: float) -> None:
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Clock advance must be non-negative and finite.")
        self._current += timedelta(seconds=seconds)
