"""Protective pump trips raised by the simulation engine."""

import pytest

from scada_simulator.domain import EquipmentState, WaterTreatmentPlant
from scada_simulator.simulation import PumpTrip, SimulationEngine


def make_engine(raw=80.0, treat=20.0, clean=10.0):
    plant = WaterTreatmentPlant.create_default()
    plant.raw_water_tank.volume_m3 = raw
    plant.treatment_tank.volume_m3 = treat
    plant.clean_water_tank.volume_m3 = clean
    plant.refresh_sensors()
    return SimulationEngine(plant), plant


def test_normal_operation_raises_no_trips():
    engine, plant = make_engine()
    plant.intake_pump.start()
    plant.transfer_pump.start()

    step = engine.step(2.0)

    assert step.trips == ()
    assert plant.intake_pump.is_running
    assert plant.transfer_pump.is_running


def test_stopped_pump_is_never_tripped():
    engine, plant = make_engine(raw=0.0)

    step = engine.step(1.0)

    assert step.trips == ()
    assert plant.intake_pump.state == EquipmentState.STOPPED


def test_intake_pump_trips_on_dry_run():
    engine, plant = make_engine(raw=0.0)
    plant.intake_pump.start()

    step = engine.step(1.0)

    assert plant.intake_pump.state == EquipmentState.FAULTED
    assert "Dry run" in (plant.intake_pump.fault_reason or "")
    assert step.intake_volume_m3 == 0.0
    assert [t.equipment_id for t in step.trips] == ["PUMP-001"]


def test_intake_pump_trips_when_treatment_tank_full():
    engine, plant = make_engine(treat=60.0)
    plant.intake_pump.start()

    step = engine.step(1.0)

    assert plant.intake_pump.state == EquipmentState.FAULTED
    assert "High-high level" in (plant.intake_pump.fault_reason or "")
    assert step.intake_volume_m3 == 0.0


def test_transfer_pump_trips_on_dry_run_and_overflow():
    engine, plant = make_engine(treat=0.0)
    plant.transfer_pump.start()
    step = engine.step(1.0)
    assert [t.equipment_id for t in step.trips] == ["PUMP-002"]
    assert "Dry run" in step.trips[0].reason

    engine, plant = make_engine(clean=100.0)
    plant.transfer_pump.start()
    step = engine.step(1.0)
    assert "High-high level" in step.trips[0].reason


def test_trip_is_reported_once_and_pump_stays_faulted():
    engine, plant = make_engine(raw=0.0)
    plant.intake_pump.start()

    first = engine.step(1.0)
    second = engine.step(1.0)

    assert len(first.trips) == 1
    assert second.trips == ()
    assert plant.intake_pump.state == EquipmentState.FAULTED


def test_trip_carries_cycle_start_timestamp():
    engine, plant = make_engine(raw=0.0)
    start = engine.clock.now()
    plant.intake_pump.start()

    step = engine.step(5.0)

    assert step.trips[0].timestamp == start
    assert step.timestamp > start


def test_pump_runs_until_source_drains_then_trips_next_cycle():
    engine, plant = make_engine(raw=1.0)  # 0.5 m3/s -> empty after 2 s
    plant.intake_pump.start()

    first = engine.step(5.0)
    assert first.intake_volume_m3 == pytest.approx(1.0)
    assert first.trips == ()

    second = engine.step(1.0)
    assert [t.equipment_id for t in second.trips] == ["PUMP-001"]


def test_tripping_one_pump_does_not_stop_the_other():
    engine, plant = make_engine(raw=0.0, treat=20.0)
    plant.intake_pump.start()
    plant.transfer_pump.start()

    step = engine.step(1.0)

    assert plant.transfer_pump.is_running
    assert step.transfer_volume_m3 == pytest.approx(0.3)


def test_faulted_pump_can_restart_after_reset_once_condition_clears():
    engine, plant = make_engine(raw=0.0)
    plant.intake_pump.start()
    engine.step(1.0)

    plant.raw_water_tank.add_water(10.0)
    plant.intake_pump.reset()
    plant.intake_pump.start()
    step = engine.step(1.0)

    assert step.trips == ()
    assert step.intake_volume_m3 == pytest.approx(0.5)


def test_water_is_conserved_across_trips():
    engine, plant = make_engine()
    total = plant.total_water_volume_m3()
    plant.intake_pump.start()
    plant.transfer_pump.start()

    trips: list[PumpTrip] = []
    for _ in range(400):
        trips.extend(engine.step(1.0).trips)

    assert plant.total_water_volume_m3() == pytest.approx(total)
    assert trips  # the long run must eventually trip a pump
