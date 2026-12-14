"""Controllable clocks for reproducible simulation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone


class Clock(ABC):
    """Abstract clock used by sensors and the simulation engine."""

    @abstractmethod
    def now(self) -> datetime:
        """Return the current time (timezone-aware UTC preferred)."""

    def advance(self, seconds: float) -> None:
        """Advance time by the given number of seconds (no-op for real clocks)."""
        pass


class RealClock(Clock):
    """Wall-clock time (production / interactive use)."""

    def now(self) -> datetime:
        return datetime.now(timezone.utc)


class SimulatedClock(Clock):
    """Deterministic clock that can be advanced by the simulation engine."""

    def __init__(self, start: datetime | None = None) -> None:
        if start is None:
            start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        if start.tzinfo is None:
            raise ValueError("SimulatedClock requires a timezone-aware datetime.")
        self._current = start

    def now(self) -> datetime:
        return self._current

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("Cannot advance clock by a negative amount.")
        self._current += timedelta(seconds=seconds)
