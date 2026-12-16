#!/usr/bin/env python3
"""Short deterministic demonstration of the M1 simulation foundation."""

from datetime import UTC, datetime

from scada_simulator.domain import WaterTreatmentPlant
from scada_simulator.simulation import SimulationEngine
from scada_simulator.time import SimulatedClock


def main() -> None:
    plant = WaterTreatmentPlant.create_default()
    clock = SimulatedClock(datetime(2026, 6, 1, 8, 0, tzinfo=UTC))
    engine = SimulationEngine(plant, clock=clock)

    print("=== Industrial SCADA Simulator – M1 Demo ===")
    print(f"Start time : {clock.now().isoformat()}")
    print(f"Initial total water: {plant.total_water_volume_m3():.2f} m³")
    print()

    plant.intake_pump.start()
    plant.transfer_pump.start()

    for i in range(1, 6):
        step = engine.step(2.0)  # 2-second steps
        print(
            f"Step {i} | t={step.elapsed_seconds:5.1f}s | "
            f"intake={step.intake_volume_m3:.3f} m³ | "
            f"transfer={step.transfer_volume_m3:.3f} m³ | "
            f"raw={plant.raw_water_tank.level_percent:5.1f}% | "
            f"treat={plant.treatment_tank.level_percent:5.1f}% | "
            f"clean={plant.clean_water_tank.level_percent:5.1f}%"
        )

    print()
    print(f"End time   : {clock.now().isoformat()}")
    print(
        f"Final total water: {plant.total_water_volume_m3():.2f} m³ "
        "(should be conserved)"
    )
    print("Demo finished.")


if __name__ == "__main__":
    main()
