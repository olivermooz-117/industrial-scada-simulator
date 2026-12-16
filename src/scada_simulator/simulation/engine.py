"""Deterministic water treatment process simulation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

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

    def step(self, delta_seconds: float) -> SimulationStep:
        if not math.isfinite(delta_seconds) or delta_seconds <= 0:
            raise ValueError("Simulation interval must be positive and finite.")

        intake_volume = 0.0
        transfer_volume = 0.0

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
        )
