"""Water treatment facility and process storage models."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from scada_simulator.domain.equipment import Pump
from scada_simulator.domain.sensors import Sensor

_REQUIRED_SENSOR_KEYS = frozenset(
    {
        "raw_tank_level",
        "treatment_tank_level",
        "clean_tank_level",
        "intake_flow",
        "transfer_flow",
    }
)


@dataclass(slots=True)
class Tank:
    """Represents a water storage tank."""

    tank_id: str
    name: str
    capacity_m3: float
    volume_m3: float

    def __post_init__(self) -> None:
        if not self.tank_id.strip() or not self.name.strip():
            raise ValueError("Tank ID and name cannot be empty.")

        if not math.isfinite(self.capacity_m3) or self.capacity_m3 <= 0:
            raise ValueError("Tank capacity must be positive and finite.")

        if not math.isfinite(self.volume_m3):
            raise ValueError("Tank volume must be finite.")

        if not 0 <= self.volume_m3 <= self.capacity_m3:
            raise ValueError("Tank volume must be within its capacity.")

    @property
    def level_percent(self) -> float:
        return (self.volume_m3 / self.capacity_m3) * 100.0

    @property
    def available_capacity_m3(self) -> float:
        return self.capacity_m3 - self.volume_m3

    def add_water(self, volume_m3: float) -> float:
        """Add water and return the actual accepted volume."""

        if not math.isfinite(volume_m3) or volume_m3 < 0:
            raise ValueError("Added water volume must be non-negative and finite.")

        accepted = min(volume_m3, self.available_capacity_m3)
        self.volume_m3 += accepted
        return accepted

    def remove_water(self, volume_m3: float) -> float:
        """Remove water and return the actual removed volume."""

        if not math.isfinite(volume_m3) or volume_m3 < 0:
            raise ValueError("Removed water volume must be non-negative and finite.")

        removed = min(volume_m3, self.volume_m3)
        self.volume_m3 -= removed
        return removed


@dataclass(slots=True)
class WaterTreatmentPlant:
    """Composes the water treatment facility."""

    raw_water_tank: Tank
    treatment_tank: Tank
    clean_water_tank: Tank
    intake_pump: Pump
    transfer_pump: Pump
    sensors: dict[str, Sensor] = field(default_factory=dict)

    def __post_init__(self) -> None:
        tank_ids = {
            self.raw_water_tank.tank_id,
            self.treatment_tank.tank_id,
            self.clean_water_tank.tank_id,
        }

        if len(tank_ids) != 3:
            raise ValueError("Tank IDs must be unique.")

        pump_ids = {
            self.intake_pump.equipment_id,
            self.transfer_pump.equipment_id,
        }

        if len(pump_ids) != 2:
            raise ValueError("Pump IDs must be unique.")

        missing_keys = sorted(_REQUIRED_SENSOR_KEYS - self.sensors.keys())
        if missing_keys:
            raise ValueError(
                "Missing required sensors: " + ", ".join(missing_keys)
            )

        sensor_ids = [sensor.sensor_id for sensor in self.sensors.values()]
        if len(sensor_ids) != len(set(sensor_ids)):
            raise ValueError("Sensor IDs must be unique.")

        self._validate_sensor_configuration()
        self._validate_initial_sensor_readings()

    def _physical_operating_limits(self) -> dict[str, tuple[float, float]]:
        """Return the physical operating range for each required sensor.

        Tank levels are percentages bounded by 0–100. Flow readings are
        bounded by zero and the associated pump's rated flow. A sensor's
        configured measurement range may be wider, but a reading must
        satisfy both its configured range and the physical operating range.
        """

        return {
            "raw_tank_level": (0.0, 100.0),
            "treatment_tank_level": (0.0, 100.0),
            "clean_tank_level": (0.0, 100.0),
            "intake_flow": (
                0.0,
                self.intake_pump.rated_flow_m3_per_second,
            ),
            "transfer_flow": (
                0.0,
                self.transfer_pump.rated_flow_m3_per_second,
            ),
        }

    def _validate_reading(
        self, sensor_id: str, reading: float, sensor: Sensor
    ) -> None:
        """Validate a reading against both physical and sensor limits."""

        if not math.isfinite(reading):
            raise ValueError(
                f"Invalid reading for {sensor_id}: {reading} is not finite."
            )

        physical_min, physical_max = self._physical_operating_limits()[
            sensor_id
        ]

        if not physical_min <= reading <= physical_max:
            raise ValueError(
                f"Invalid reading for {sensor_id}: {reading} {sensor.unit} "
                f"is outside the physical operating range "
                f"[{physical_min}, {physical_max}] {sensor.unit}."
            )

        if not sensor.min_value <= reading <= sensor.max_value:
            raise ValueError(
                f"Invalid reading for {sensor_id}: {reading} {sensor.unit} "
                f"is outside the permitted range "
                f"[{sensor.min_value}, {sensor.max_value}] {sensor.unit}."
            )

    def _validate_sensor_configuration(self) -> None:
        """Validate the semantic configuration of required sensors.

        Each sensor's permitted range must include its complete required
        operating range. The configured minimum may be below zero and the
        configured maximum may exceed the required maximum.
        """

        intake_pump_flow = self.intake_pump.rated_flow_m3_per_second
        transfer_pump_flow = self.transfer_pump.rated_flow_m3_per_second

        contracts = {
            "raw_tank_level": ("%", 0.0, 100.0),
            "treatment_tank_level": ("%", 0.0, 100.0),
            "clean_tank_level": ("%", 0.0, 100.0),
            "intake_flow": ("m3/s", 0.0, intake_pump_flow),
            "transfer_flow": ("m3/s", 0.0, transfer_pump_flow),
        }

        for sensor_id, (required_unit, required_min, required_max) in (
            contracts.items()
        ):
            sensor = self.sensors[sensor_id]

            if sensor.unit != required_unit:
                raise ValueError(
                    f"{sensor_id} must use unit {required_unit!r}, "
                    f"got {sensor.unit!r}."
                )

            if not sensor.min_value <= required_min:
                raise ValueError(
                    f"{sensor_id} minimum {sensor.min_value} {sensor.unit} "
                    f"does not cover the required operating range "
                    f"starting at {required_min} {required_unit}."
                )

            if not sensor.max_value >= required_max:
                raise ValueError(
                    f"{sensor_id} maximum {sensor.max_value} {sensor.unit} "
                    f"does not cover the required operating range up to "
                    f"{required_max} {required_unit}."
                )

    def _validate_initial_sensor_readings(self) -> None:
        """Check level sensors match tanks and all readings are within limits."""

        expected_levels = {
            "raw_tank_level": self.raw_water_tank.level_percent,
            "treatment_tank_level": self.treatment_tank.level_percent,
            "clean_tank_level": self.clean_water_tank.level_percent,
        }

        for sensor_id, expected_level in expected_levels.items():
            sensor = self.sensors[sensor_id]

            if not math.isclose(
                sensor.value,
                expected_level,
                rel_tol=1e-9,
                abs_tol=1e-9,
            ):
                raise ValueError(
                    f"Initial reading for {sensor_id} "
                    f"({sensor.value}) does not match tank level "
                    f"({expected_level})."
                )

        for sensor_id, sensor in self.sensors.items():
            if sensor_id not in self._physical_operating_limits():
                continue

            self._validate_reading(sensor_id, sensor.value, sensor)

    @classmethod
    def create_default(cls) -> WaterTreatmentPlant:
        """Create the default simulated water treatment facility."""

        return cls(
            raw_water_tank=Tank(
                tank_id="TANK-001",
                name="Raw Water Tank",
                capacity_m3=100.0,
                volume_m3=80.0,
            ),
            treatment_tank=Tank(
                tank_id="TANK-002",
                name="Treatment Tank",
                capacity_m3=60.0,
                volume_m3=20.0,
            ),
            clean_water_tank=Tank(
                tank_id="TANK-003",
                name="Clean Water Tank",
                capacity_m3=100.0,
                volume_m3=10.0,
            ),
            intake_pump=Pump(
                equipment_id="PUMP-001",
                name="Raw Water Intake Pump",
                rated_flow_m3_per_second=0.5,
            ),
            transfer_pump=Pump(
                equipment_id="PUMP-002",
                name="Treatment Transfer Pump",
                rated_flow_m3_per_second=0.3,
            ),
            sensors={
                "raw_tank_level": Sensor(
                    sensor_id="SENSOR-001",
                    name="Raw Tank Level",
                    unit="%",
                    min_value=0.0,
                    max_value=100.0,
                    value=80.0,
                ),
                "treatment_tank_level": Sensor(
                    sensor_id="SENSOR-002",
                    name="Treatment Tank Level",
                    unit="%",
                    min_value=0.0,
                    max_value=100.0,
                    value=100.0 / 3.0,
                ),
                "clean_tank_level": Sensor(
                    sensor_id="SENSOR-003",
                    name="Clean Water Tank Level",
                    unit="%",
                    min_value=0.0,
                    max_value=100.0,
                    value=10.0,
                ),
                "intake_flow": Sensor(
                    sensor_id="SENSOR-004",
                    name="Intake Pump Flow",
                    unit="m3/s",
                    min_value=0.0,
                    max_value=0.5,
                    value=0.0,
                ),
                "transfer_flow": Sensor(
                    sensor_id="SENSOR-005",
                    name="Transfer Pump Flow",
                    unit="m3/s",
                    min_value=0.0,
                    max_value=0.3,
                    value=0.0,
                ),
            },
        )

    def refresh_sensors(
        self,
        intake_flow_m3_per_second: float = 0.0,
        transfer_flow_m3_per_second: float = 0.0,
        at: datetime | None = None,
    ) -> None:
        """Atomically synchronise sensor readings with physical plant state.

        Every required sensor must be present and every proposed reading must
        be valid before any sensor value or timestamp is mutated. If any
        reading is invalid, no sensor is updated.

        *at* is an optional timezone-aware datetime used for all sensor
        timestamps in this refresh (supports simulated clocks).
        """

        missing_keys = sorted(_REQUIRED_SENSOR_KEYS - self.sensors.keys())
        if missing_keys:
            raise ValueError(
                "Missing required sensors: " + ", ".join(missing_keys)
            )

        proposed_readings = {
            "raw_tank_level": float(self.raw_water_tank.level_percent),
            "treatment_tank_level": float(self.treatment_tank.level_percent),
            "clean_tank_level": float(self.clean_water_tank.level_percent),
            "intake_flow": float(intake_flow_m3_per_second),
            "transfer_flow": float(transfer_flow_m3_per_second),
        }

        # Validate every proposed reading before mutating any sensor.
        for sensor_id, reading in proposed_readings.items():
            sensor = self.sensors[sensor_id]
            self._validate_reading(sensor_id, reading, sensor)

        # All readings validated: update every sensor consistently.
        for sensor_id, reading in proposed_readings.items():
            self.sensors[sensor_id].update(reading, at=at)

    def snapshot(self) -> dict[str, Any]:
        """Return the full plant state as plain, JSON-serialisable data.

        This is the single read interface for consumers such as the Modbus
        server (M2) and data acquisition (M3), so they never reach into
        domain objects. Keys of ``sensors`` are the stable sensor keys
        (e.g. ``raw_tank_level``); tanks and pumps are keyed by their IDs.
        """

        tanks = (self.raw_water_tank, self.treatment_tank, self.clean_water_tank)
        pumps = (self.intake_pump, self.transfer_pump)
        return {
            "tanks": {
                t.tank_id: {
                    "name": t.name,
                    "capacity_m3": t.capacity_m3,
                    "volume_m3": t.volume_m3,
                    "level_percent": t.level_percent,
                }
                for t in tanks
            },
            "pumps": {
                p.equipment_id: {
                    "name": p.name,
                    "state": p.state.value,
                    "rated_flow_m3_per_second": p.rated_flow_m3_per_second,
                    "fault_reason": p.fault_reason,
                }
                for p in pumps
            },
            "sensors": {
                key: sensor.to_dict() for key, sensor in self.sensors.items()
            },
            "total_water_volume_m3": self.total_water_volume_m3(),
        }

    def total_water_volume_m3(self) -> float:
        """Return total water volume across all three tanks."""

        return (
            self.raw_water_tank.volume_m3
            + self.treatment_tank.volume_m3
            + self.clean_water_tank.volume_m3
        )
