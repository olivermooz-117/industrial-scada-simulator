"""Deterministic water treatment process simulation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from scada_simulator.domain.equipment import Pump
from scada_simulator.domain.plant import Tank, WaterTreatmentPlant
from scada_simulator.time.clock import Clock, SimulatedClock


@dataclass(frozen=True, slots=True)
class SimulationStep:
    """Results from one simulation cycle."""

    elapsed_seconds: float
    intake_volume_m3: float
    transfer_volume_m3: float
    intake_flow_m3_per_second: float
    transfer_flow_m3_per_second: float
    timestamp: datetime
    trips: tuple[PumpTrip, ...] = ()


@dataclass(frozen=True, slots=True)
class PumpTrip:
    """A protective trip raised by the engine during one simulation cycle."""

    equipment_id: str
    reason: str
    timestamp: datetime


# Volumes at or below this are treated as empty/full (float residue guard).
_VOLUME_EPSILON_M3 = 1e-9


class SimulationEngine:
    """Advances the water treatment process over time."""

    def __init__(
        self,
        plant: WaterTreatmentPlant,
        clock: Clock | None = None,
    ) -> None:
        self.plant = plant
        self.clock = clock or SimulatedClock()
        self.elapsed_seconds = 0.0

    @staticmethod
    def _transfer_water(
        source: Tank,
        destination: Tank,
        requested_volume_m3: float,
    ) -> float:
        available = min(
            requested_volume_m3,
            source.volume_m3,
            destination.available_capacity_m3,
        )
        removed = source.remove_water(available)
        accepted = destination.add_water(removed)
        if not math.isclose(removed, accepted, rel_tol=1e-12, abs_tol=1e-12):
            raise RuntimeError("Water transfer conservation error.")
        return accepted

    def snapshot(self) -> dict[str, Any]:
        """Return the plant snapshot plus simulation time and active faults."""

        data = self.plant.snapshot()
        data["simulation"] = {
            "timestamp": self.clock.now().isoformat(),
            "elapsed_seconds": self.elapsed_seconds,
        }
        data["active_faults"] = [
            {"equipment_id": pump_id, "reason": pump["fault_reason"]}
            for pump_id, pump in data["pumps"].items()
            if pump["state"] == "faulted"
        ]
        return data

    @staticmethod
    def _interlock_reason(source: Tank, destination: Tank) -> str | None:
        """Return a trip reason if running a pump would be unsafe, else None."""

        if source.volume_m3 <= _VOLUME_EPSILON_M3:
            return f"Dry run protection: {source.name} is empty."
        if destination.available_capacity_m3 <= _VOLUME_EPSILON_M3:
            return f"High-high level protection: {destination.name} is full."
        return None

    def _protect(
        self, pump: Pump, source: Tank, destination: Tank, at: datetime
    ) -> PumpTrip | None:
        """Trip a running pump whose interlock condition is active."""

        if not pump.is_running:
            return None
        reason = self._interlock_reason(source, destination)
        if reason is None:
            return None
        pump.trip(reason)
        return PumpTrip(pump.equipment_id, reason, at)

    def step(self, delta_seconds: float) -> SimulationStep:
        if not math.isfinite(delta_seconds) or delta_seconds <= 0:
            raise ValueError("Simulation interval must be positive and finite.")

        intake_volume = 0.0
        transfer_volume = 0.0

        # Protective interlocks are evaluated before any water moves, using
        # the time at the start of this cycle.
        started_at = self.clock.now()
        plant = self.plant
        trips = tuple(
            trip
            for trip in (
                self._protect(
                    plant.intake_pump,
                    plant.raw_water_tank,
                    plant.treatment_tank,
                    started_at,
                ),
                self._protect(
                    plant.transfer_pump,
                    plant.treatment_tank,
                    plant.clean_water_tank,
                    started_at,
                ),
            )
            if trip is not None
        )

        if self.plant.intake_pump.is_running:
            requested = (
                self.plant.intake_pump.rated_flow_m3_per_second * delta_seconds
            )
            intake_volume = self._transfer_water(
                self.plant.raw_water_tank,
                self.plant.treatment_tank,
                requested,
            )

        if self.plant.transfer_pump.is_running:
            requested = (
                self.plant.transfer_pump.rated_flow_m3_per_second * delta_seconds
            )
            transfer_volume = self._transfer_water(
                self.plant.treatment_tank,
                self.plant.clean_water_tank,
                requested,
            )

        self.elapsed_seconds += delta_seconds
        self.clock.advance(delta_seconds)

        intake_flow = intake_volume / delta_seconds
        transfer_flow = transfer_volume / delta_seconds

        # Pass the controlled time into sensor updates
        now = self.clock.now()
        self.plant.refresh_sensors(
            intake_flow_m3_per_second=intake_flow,
            transfer_flow_m3_per_second=transfer_flow,
            at=now,
        )

        return SimulationStep(
            elapsed_seconds=self.elapsed_seconds,
            intake_volume_m3=intake_volume,
            transfer_volume_m3=transfer_volume,
            intake_flow_m3_per_second=intake_flow,
            transfer_flow_m3_per_second=transfer_flow,
            timestamp=now,
            trips=trips,
        )
