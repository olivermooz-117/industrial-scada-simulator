"""Validated industrial sensor models."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import math


@dataclass(slots=True)
class Sensor:
    """Represents an industrial measurement sensor."""

    sensor_id: str
    name: str
    unit: str
    min_value: float
    max_value: float
    value: float
    timestamp: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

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

    def _validate_value(self, value: float) -> None:
        if not math.isfinite(value):
            raise ValueError("Sensor reading must be finite.")

        if not self.min_value <= value <= self.max_value:
            raise ValueError(
                f"{self.name} reading {value} {self.unit} "
                f"is outside the permitted range "
                f"[{self.min_value}, {self.max_value}]."
            )

    def update(self, value: float) -> None:
        """Update the sensor reading and timestamp."""

        self._validate_value(value)
        self.value = float(value)
        self.timestamp = datetime.now(timezone.utc)

    def to_dict(self) -> dict:
        """Return a serialisable representation."""

        return {
            "sensor_id": self.sensor_id,
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "timestamp": self.timestamp.isoformat(),
        }
