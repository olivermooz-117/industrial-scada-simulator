"""Plain-data snapshots for downstream consumers (Modbus, acquisition)."""

import json

import pytest

from scada_simulator.domain import WaterTreatmentPlant
from scada_simulator.simulation import SimulationEngine


def test_plant_snapshot_structure():
    snap = WaterTreatmentPlant.create_default().snapshot()

    assert set(snap) == {"tanks", "pumps", "sensors", "total_water_volume_m3"}
    assert set(snap["tanks"]) == {"TANK-001", "TANK-002", "TANK-003"}
    assert set(snap["pumps"]) == {"PUMP-001", "PUMP-002"}
    assert set(snap["sensors"]) == {
        "raw_tank_level",
        "treatment_tank_level",
        "clean_tank_level",
        "intake_flow",
        "transfer_flow",
    }
    assert snap["tanks"]["TANK-001"]["level_percent"] == pytest.approx(80.0)
    assert snap["pumps"]["PUMP-001"]["state"] == "stopped"
    assert snap["pumps"]["PUMP-001"]["fault_reason"] is None
    assert snap["total_water_volume_m3"] == pytest.approx(110.0)


def test_snapshot_is_json_serialisable():
    engine = SimulationEngine(WaterTreatmentPlant.create_default())
    engine.plant.intake_pump.start()
    engine.step(2.0)

    text = json.dumps(engine.snapshot())

    assert json.loads(text)["simulation"]["elapsed_seconds"] == 2.0


def test_snapshot_is_a_copy_not_a_live_view():
    plant = WaterTreatmentPlant.create_default()
    snap = plant.snapshot()

    plant.raw_water_tank.remove_water(10.0)

    assert snap["tanks"]["TANK-001"]["volume_m3"] == pytest.approx(80.0)


def test_snapshot_reflects_running_state_and_flow():
    engine = SimulationEngine(WaterTreatmentPlant.create_default())
    engine.plant.intake_pump.start()
    engine.step(2.0)

    snap = engine.snapshot()

    assert snap["pumps"]["PUMP-001"]["state"] == "running"
    assert snap["sensors"]["intake_flow"]["value"] == pytest.approx(0.5)
    assert snap["active_faults"] == []
    assert snap["simulation"]["timestamp"] == engine.clock.now().isoformat()


def test_snapshot_lists_active_faults_until_reset():
    engine = SimulationEngine(WaterTreatmentPlant.create_default())
    engine.plant.raw_water_tank.remove_water(80.0)
    engine.plant.refresh_sensors()
    engine.plant.intake_pump.start()
    engine.step(1.0)

    faults = engine.snapshot()["active_faults"]
    assert [f["equipment_id"] for f in faults] == ["PUMP-001"]
    assert "Dry run" in faults[0]["reason"]

    engine.plant.intake_pump.reset()
    assert engine.snapshot()["active_faults"] == []


def test_snapshot_sensor_entries_match_sensor_to_dict():
    plant = WaterTreatmentPlant.create_default()

    snap = plant.snapshot()

    for key, sensor in plant.sensors.items():
        assert snap["sensors"][key] == sensor.to_dict()
