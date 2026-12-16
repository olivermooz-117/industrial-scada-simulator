"""Validated industrial sensor models."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

from scada_simulator.time.clock import Clock, RealClock


@dataclass(slots=True)
class Sensor:
    """Represents an industrial measurement sensor."""

    sensor_id: str
    name: str
    unit: str
    min_value: float
    max_value: float
    value: float
    timestamp: datetime | None = None
    _clock: Clock = field(default_factory=RealClock, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not self.sensor_id.strip():
            raise ValueError("Sensor ID cannot be empty.")
        if not self.name.strip():
            raise ValueError("Sensor name cannot be empty.")
        if not self.unit.strip():
            raise ValueError("Sensor unit cannot be empty.")
        if not math.isfinite(self.min_value):
            raise ValueError("Minimum value must be finite.")
        if not math.isfinite(self.max_value):
            raise ValueError("Maximum value must be finite.")
        if self.min_value >= self.max_value:
            raise ValueError("Minimum must be less than maximum.")

        self._validate_value(self.value)

        if self.timestamp is None:
            object.__setattr__(self, "timestamp", self._clock.now())
        elif self.timestamp.tzinfo is None:
            raise ValueError("Sensor timestamp must be timezone-aware.")

    def _validate_value(self, value: float) -> None:
        if not math.isfinite(value):
            raise ValueError("Sensor reading must be finite.")
        if not self.min_value <= value <= self.max_value:
            raise ValueError(
                f"{self.name} reading {value} {self.unit} "
                f"is outside the permitted range "
                f"[{self.min_value}, {self.max_value}]."
            )

    def update(self, value: float, at: datetime | None = None) -> None:
        """Update the sensor reading and timestamp.

        If *at* is provided it is used; otherwise the injected clock is used.
        Failed updates leave both value and timestamp unchanged.
        """
        self._validate_value(value)
        new_ts = at if at is not None else self._clock.now()
        if new_ts.tzinfo is None:
            raise ValueError("Timestamp must be timezone-aware.")
        self.value = float(value)
        self.timestamp = new_ts

    def to_dict(self) -> dict[str, object]:
        assert self.timestamp is not None  # set in __post_init__
        return {
            "sensor_id": self.sensor_id,
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "timestamp": self.timestamp.isoformat(),
        }
