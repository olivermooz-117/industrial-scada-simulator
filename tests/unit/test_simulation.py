"""Unit tests for the industrial simulation foundation."""

import math

import pytest

from scada_simulator.domain import (
    EquipmentState,
    Pump,
    Sensor,
    Tank,
    WaterTreatmentPlant,
)
from scada_simulator.simulation import SimulationEngine


# --------------------------------------------------
# Sensor tests
# --------------------------------------------------

def test_sensor_initialisation():
    sensor = Sensor(
        sensor_id="SENSOR-TEST",
        name="Tank Level",
        unit="%",
        min_value=0,
        max_value=100,
        value=50,
    )

    assert sensor.value == 50
    assert sensor.unit == "%"


def test_sensor_rejects_out_of_range_value():
    with pytest.raises(ValueError):
        Sensor("S1", "Level", "%", 0, 100, 110)


def test_sensor_rejects_nan():
    with pytest.raises(ValueError):
        Sensor("S1", "Level", "%", 0, 100, math.nan)


def test_sensor_update_changes_reading():
    sensor = Sensor("S1", "Pressure", "bar", 0, 10, 5)

    sensor.update(7.5)

    assert sensor.value == 7.5


def test_sensor_update_rejects_invalid_reading():
    sensor = Sensor("S1", "Pressure", "bar", 0, 10, 5)

    with pytest.raises(ValueError):
        sensor.update(15)

    assert sensor.value == 5


def test_sensor_serialisation():
    sensor = Sensor("S1", "Temperature", "C", 0, 100, 25)

    result = sensor.to_dict()

    assert result["sensor_id"] == "S1"
    assert result["value"] == 25
    assert result["unit"] == "C"
    assert isinstance(result["timestamp"], str)


# --------------------------------------------------
# Tank tests
# --------------------------------------------------

def test_tank_level_percentage():
    tank = Tank("T1", "Raw Water", 100, 40)

    assert tank.level_percent == 40


def test_tank_add_water():
    tank = Tank("T1", "Raw Water", 100, 40)

    accepted = tank.add_water(20)

    assert accepted == 20
    assert tank.volume_m3 == 60


def test_tank_rejects_overflow():
    tank = Tank("T1", "Raw Water", 100, 90)

    accepted = tank.add_water(20)

    assert accepted == 10
    assert tank.volume_m3 == 100


def test_tank_remove_water():
    tank = Tank("T1", "Raw Water", 100, 40)

    removed = tank.remove_water(15)

    assert removed == 15
    assert tank.volume_m3 == 25


def test_tank_cannot_have_negative_volume():
    tank = Tank("T1", "Raw Water", 100, 10)

    removed = tank.remove_water(20)

    assert removed == 10
    assert tank.volume_m3 == 0


def test_tank_rejects_invalid_capacity():
    with pytest.raises(ValueError):
        Tank("T1", "Raw Water", 0, 0)


# --------------------------------------------------
# Pump tests
# --------------------------------------------------

def test_pump_starts():
    pump = Pump("P1", "Intake Pump", 0.5)

    pump.start()

    assert pump.state == EquipmentState.RUNNING
    assert pump.is_running


def test_pump_stops():
    pump = Pump("P1", "Intake Pump", 0.5)

    pump.start()
    pump.stop()

    assert pump.state == EquipmentState.STOPPED
    assert not pump.is_running


def test_faulted_pump_cannot_start():
    pump = Pump("P1", "Intake Pump", 0.5)

    pump.trip("Motor overheating")

    with pytest.raises(RuntimeError):
        pump.start()


def test_pump_fault_reset():
    pump = Pump("P1", "Intake Pump", 0.5)

    pump.trip("Motor overheating")
    pump.reset()

    assert pump.state == EquipmentState.STOPPED
    assert pump.fault_reason is None


def test_pump_rejects_empty_fault_reason():
    pump = Pump("P1", "Intake Pump", 0.5)

    with pytest.raises(ValueError):
        pump.trip(" ")


# --------------------------------------------------
# Plant tests
# --------------------------------------------------

def test_default_plant_initialisation():
    plant = WaterTreatmentPlant.create_default()

    assert plant.raw_water_tank.volume_m3 == 80
    assert plant.treatment_tank.volume_m3 == 20
    assert plant.clean_water_tank.volume_m3 == 10


def test_default_plant_has_five_sensors():
    plant = WaterTreatmentPlant.create_default()

    assert len(plant.sensors) == 5


def test_plant_initial_sensors_match_tank_levels():
    plant = WaterTreatmentPlant.create_default()

    assert plant.sensors["raw_tank_level"].value == 80
    assert plant.sensors["clean_tank_level"].value == 10


# --------------------------------------------------
# Simulation engine tests
# --------------------------------------------------

def test_simulation_does_not_move_water_when_pumps_stopped():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    result = engine.step(10)

    assert result.intake_volume_m3 == 0
    assert result.transfer_volume_m3 == 0


def test_intake_pump_transfers_water():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    plant.intake_pump.start()

    result = engine.step(2)

    assert result.intake_volume_m3 == pytest.approx(1.0)
    assert plant.raw_water_tank.volume_m3 == pytest.approx(79.0)
    assert plant.treatment_tank.volume_m3 == pytest.approx(21.0)


def test_transfer_pump_transfers_water():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    plant.transfer_pump.start()

    result = engine.step(2)

    assert result.transfer_volume_m3 == pytest.approx(0.6)
    assert plant.treatment_tank.volume_m3 == pytest.approx(19.4)
    assert plant.clean_water_tank.volume_m3 == pytest.approx(10.6)


def test_water_is_conserved_during_simulation():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    initial_volume = plant.total_water_volume_m3()

    plant.intake_pump.start()
    plant.transfer_pump.start()

    for _ in range(20):
        engine.step(1)

    assert plant.total_water_volume_m3() == pytest.approx(
        initial_volume
    )


def test_simulation_respects_tank_capacity():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    plant.treatment_tank.volume_m3 = 59.9
    plant.intake_pump.start()

    result = engine.step(10)

    assert result.intake_volume_m3 == pytest.approx(0.1)
    assert plant.treatment_tank.volume_m3 <= 60


def test_simulation_respects_empty_source_tank():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    plant.raw_water_tank.volume_m3 = 0
    plant.intake_pump.start()

    result = engine.step(10)

    assert result.intake_volume_m3 == 0


def test_faulted_pump_does_not_transfer_water():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    plant.intake_pump.trip("Motor failure")

    result = engine.step(10)

    assert result.intake_volume_m3 == 0


def test_simulation_rejects_zero_interval():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    with pytest.raises(ValueError):
        engine.step(0)


def test_simulation_rejects_negative_interval():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    with pytest.raises(ValueError):
        engine.step(-1)


def test_simulation_rejects_non_finite_interval():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    with pytest.raises(ValueError):
        engine.step(math.inf)


def test_simulation_updates_sensor_readings():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    plant.intake_pump.start()

    engine.step(2)

    assert plant.sensors["raw_tank_level"].value == pytest.approx(79)
    assert plant.sensors["intake_flow"].value == pytest.approx(0.5)


def test_simulation_tracks_elapsed_time():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    engine.step(2)
    engine.step(3)

    assert engine.elapsed_seconds == 5


# --------------------------------------------------
# Additional sensor validation tests
# --------------------------------------------------


def test_sensor_rejects_empty_sensor_id():
    with pytest.raises(ValueError):
        Sensor("   ", "Level", "%", 0, 100, 50)


def test_sensor_rejects_empty_name():
    with pytest.raises(ValueError):
        Sensor("S1", "   ", "%", 0, 100, 50)


def test_sensor_rejects_empty_unit():
    with pytest.raises(ValueError):
        Sensor("S1", "Level", "   ", 0, 100, 50)


def test_sensor_rejects_infinite_min_value():
    with pytest.raises(ValueError):
        Sensor("S1", "Level", "%", math.inf, 100, 50)


def test_sensor_rejects_nan_max_value():
    with pytest.raises(ValueError):
        Sensor("S1", "Level", "%", 0, math.nan, 50)


def test_sensor_rejects_minimum_equal_to_maximum():
    with pytest.raises(ValueError):
        Sensor("S1", "Level", "%", 50, 50, 50)


def test_sensor_rejects_minimum_greater_than_maximum():
    with pytest.raises(ValueError):
        Sensor("S1", "Level", "%", 100, 0, 50)


def test_sensor_rejects_non_finite_initial_reading():
    with pytest.raises(ValueError):
        Sensor("S1", "Level", "%", 0, 100, math.inf)


def test_sensor_update_rejects_out_of_range_reading():
    sensor = Sensor("S1", "Pressure", "bar", 0, 10, 5)

    with pytest.raises(ValueError):
        sensor.update(15)

    assert sensor.value == 5


def test_sensor_failed_update_preserves_value_and_timestamp():
    sensor = Sensor("S1", "Pressure", "bar", 0, 10, 5)
    previous_timestamp = sensor.timestamp

    with pytest.raises(ValueError):
        sensor.update(math.nan)

    assert sensor.value == 5
    assert sensor.timestamp == previous_timestamp


# --------------------------------------------------
# Additional tank validation tests
# --------------------------------------------------


def test_tank_rejects_empty_tank_id():
    with pytest.raises(ValueError):
        Tank("   ", "Raw Water", 100, 40)


def test_tank_rejects_empty_name():
    with pytest.raises(ValueError):
        Tank("T1", "   ", 100, 40)


def test_tank_rejects_invalid_capacity():
    for capacity in (0, -10, math.nan, math.inf):
        with pytest.raises(ValueError):
            Tank("T1", "Raw Water", capacity, 40)


def test_tank_rejects_negative_volume():
    with pytest.raises(ValueError):
        Tank("T1", "Raw Water", 100, -5)


def test_tank_rejects_volume_exceeding_capacity():
    with pytest.raises(ValueError):
        Tank("T1", "Raw Water", 100, 150)


def test_tank_rejects_non_finite_volume():
    with pytest.raises(ValueError):
        Tank("T1", "Raw Water", 100, math.nan)


def test_tank_add_water_rejects_invalid_volume():
    tank = Tank("T1", "Raw Water", 100, 40)

    with pytest.raises(ValueError):
        tank.add_water(-5)

    with pytest.raises(ValueError):
        tank.add_water(math.inf)

    assert tank.volume_m3 == 40


def test_tank_remove_water_rejects_invalid_volume():
    tank = Tank("T1", "Raw Water", 100, 40)

    with pytest.raises(ValueError):
        tank.remove_water(-5)

    with pytest.raises(ValueError):
        tank.remove_water(math.inf)

    assert tank.volume_m3 == 40


# --------------------------------------------------
# Additional pump validation tests
# --------------------------------------------------


def test_pump_rejects_empty_equipment_id():
    with pytest.raises(ValueError):
        Pump("   ", "Pump", 0.5)


def test_pump_rejects_empty_name():
    with pytest.raises(ValueError):
        Pump("P1", "   ", 0.5)


def test_pump_rejects_invalid_rated_flow():
    for rated_flow in (0, -0.5, math.nan, math.inf):
        with pytest.raises(ValueError):
            Pump("P1", "Pump", rated_flow)


def test_pump_rejects_invalid_state():
    with pytest.raises(ValueError):
        Pump("P1", "Pump", 0.5, state="running")


def test_faulted_pump_cannot_be_stopped():
    pump = Pump("P1", "Pump", 0.5)
    pump.trip("Motor failure")

    with pytest.raises(RuntimeError):
        pump.stop()

    assert pump.state == EquipmentState.FAULTED


def test_reset_on_non_faulted_pump_rejected():
    pump = Pump("P1", "Pump", 0.5)

    with pytest.raises(RuntimeError):
        pump.reset()


def test_trip_rejects_whitespace_fault_reason():
    pump = Pump("P1", "Pump", 0.5)

    with pytest.raises(ValueError):
        pump.trip("   ")


def test_pump_rejects_whitespace_fault_reason_for_faulted_pump():
    with pytest.raises(ValueError):
        Pump(
            "P1",
            "Pump",
            0.5,
            state=EquipmentState.FAULTED,
            fault_reason="   ",
        )


def test_pump_rejects_none_fault_reason_for_faulted_pump():
    with pytest.raises(ValueError):
        Pump("P1", "Pump", 0.5, state=EquipmentState.FAULTED)


def test_pump_allows_faulted_state_with_valid_fault_reason():
    pump = Pump(
        "P1",
        "Pump",
        0.5,
        state=EquipmentState.FAULTED,
        fault_reason="Motor failure",
    )

    assert pump.state == EquipmentState.FAULTED
    assert pump.fault_reason == "Motor failure"


# --------------------------------------------------
# Sensor engineering-unit contract tests
# --------------------------------------------------


def _base_plant_kwargs() -> dict:
    return {
        "raw_water_tank": Tank("T1", "Raw", 100, 10),
        "treatment_tank": Tank("T2", "Treatment", 60, 10),
        "clean_water_tank": Tank("T3", "Clean", 100, 10),
        "intake_pump": Pump("P1", "Intake", 0.5),
        "transfer_pump": Pump("P2", "Transfer", 0.3),
        "sensors": {
            "raw_tank_level": Sensor("S1", "Raw Level", "%", 0, 100, 10),
            "treatment_tank_level": Sensor(
                "S2", "Treatment Level", "%", 0, 100, 100 / 6
            ),
            "clean_tank_level": Sensor("S3", "Clean Level", "%", 0, 100, 10),
            "intake_flow": Sensor("S4", "Intake Flow", "m3/s", 0, 0.5, 0),
            "transfer_flow": Sensor("S5", "Transfer Flow", "m3/s", 0, 0.3, 0),
        },
    }


def test_plant_rejects_incorrect_tank_level_sensor_unit():
    kwargs = _base_plant_kwargs()
    kwargs["sensors"]["raw_tank_level"] = Sensor("S1", "Raw Level", "m3", 0, 100, 10)

    with pytest.raises(ValueError):
        WaterTreatmentPlant(**kwargs)


def test_plant_rejects_incorrect_flow_sensor_unit():
    kwargs = _base_plant_kwargs()
    kwargs["sensors"]["intake_flow"] = Sensor("S4", "Intake Flow", "%", 0, 0.5, 0)

    with pytest.raises(ValueError):
        WaterTreatmentPlant(**kwargs)


def test_plant_rejects_tank_level_range_not_covering_zero_to_hundred():
    kwargs = _base_plant_kwargs()
    kwargs["sensors"]["raw_tank_level"] = Sensor("S1", "Raw Level", "%", 10, 90, 10)

    with pytest.raises(ValueError):
        WaterTreatmentPlant(**kwargs)


def test_plant_rejects_intake_flow_range_insufficient_for_rated_flow():
    kwargs = _base_plant_kwargs()
    kwargs["sensors"]["intake_flow"] = Sensor("S4", "Intake Flow", "m3/s", 0, 0.4, 0)

    with pytest.raises(ValueError):
        WaterTreatmentPlant(**kwargs)


def test_plant_rejects_transfer_flow_range_insufficient_for_rated_flow():
    kwargs = _base_plant_kwargs()
    kwargs["sensors"]["transfer_flow"] = Sensor(
        "S5", "Transfer Flow", "m3/s", 0, 0.2, 0
    )

    with pytest.raises(ValueError):
        WaterTreatmentPlant(**kwargs)


def test_plant_accepts_sensor_ranges_wider_than_required():
    kwargs = _base_plant_kwargs()
    kwargs["sensors"]["raw_tank_level"] = Sensor("S1", "Raw Level", "%", -10, 110, 10)
    kwargs["sensors"]["intake_flow"] = Sensor(
        "S4", "Intake Flow", "m3/s", -1.0, 1.0, 0
    )

    WaterTreatmentPlant(**kwargs)


def test_default_plant_satisfies_sensor_contracts():
    plant = WaterTreatmentPlant.create_default()

    assert plant.sensors["raw_tank_level"].unit == "%"
    assert plant.sensors["intake_flow"].unit == "m3/s"
    assert plant.sensors["transfer_flow"].unit == "m3/s"


# --------------------------------------------------
# Additional plant validation tests
# --------------------------------------------------


def test_plant_rejects_duplicate_tank_ids():
    with pytest.raises(ValueError):
        WaterTreatmentPlant(
            raw_water_tank=Tank("T1", "Tank One", 100, 10),
            treatment_tank=Tank("T1", "Tank Two", 60, 10),
            clean_water_tank=Tank("T3", "Tank Three", 100, 10),
            intake_pump=Pump("P1", "Pump One", 0.5),
            transfer_pump=Pump("P2", "Pump Two", 0.3),
        )


def test_plant_rejects_duplicate_pump_ids():
    with pytest.raises(ValueError):
        WaterTreatmentPlant(
            raw_water_tank=Tank("T1", "Raw", 100, 10),
            treatment_tank=Tank("T2", "Treatment", 60, 10),
            clean_water_tank=Tank("T3", "Clean", 100, 10),
            intake_pump=Pump("P1", "Pump One", 0.5),
            transfer_pump=Pump("P1", "Pump Two", 0.3),
        )


def test_plant_rejects_missing_required_sensors():
    with pytest.raises(ValueError):
        WaterTreatmentPlant(
            raw_water_tank=Tank("T1", "Raw", 100, 10),
            treatment_tank=Tank("T2", "Treatment", 60, 10),
            clean_water_tank=Tank("T3", "Clean", 100, 10),
            intake_pump=Pump("P1", "Pump One", 0.5),
            transfer_pump=Pump("P2", "Pump Two", 0.3),
            sensors={"raw_tank_level": Sensor("S1", "Raw", "%", 0, 100, 10)},
        )


def test_plant_rejects_duplicate_sensor_ids():
    with pytest.raises(ValueError):
        WaterTreatmentPlant(
            raw_water_tank=Tank("T1", "Raw", 100, 10),
            treatment_tank=Tank("T2", "Treatment", 60, 10),
            clean_water_tank=Tank("T3", "Clean", 100, 10),
            intake_pump=Pump("P1", "Pump One", 0.5),
            transfer_pump=Pump("P2", "Pump Two", 0.3),
            sensors={
                "raw_tank_level": Sensor("S1", "Raw Level", "%", 0, 100, 10),
                "treatment_tank_level": Sensor(
                    "S1", "Treatment Level", "%", 0, 100, 10
                ),
                "clean_tank_level": Sensor("S3", "Clean Level", "%", 0, 100, 10),
                "intake_flow": Sensor("S4", "Intake Flow", "m3/s", 0, 1, 0),
                "transfer_flow": Sensor("S5", "Transfer Flow", "m3/s", 0, 1, 0),
            },
        )


def test_plant_rejects_sensor_inconsistent_with_tank_level():
    with pytest.raises(ValueError):
        WaterTreatmentPlant(
            raw_water_tank=Tank("T1", "Raw", 100, 10),
            treatment_tank=Tank("T2", "Treatment", 60, 10),
            clean_water_tank=Tank("T3", "Clean", 100, 10),
            intake_pump=Pump("P1", "Pump One", 0.5),
            transfer_pump=Pump("P2", "Pump Two", 0.3),
            sensors={
                "raw_tank_level": Sensor("S1", "Raw Level", "%", 0, 100, 50),
                "treatment_tank_level": Sensor(
                    "S2", "Treatment Level", "%", 0, 100, 100 / 6
                ),
                "clean_tank_level": Sensor("S3", "Clean Level", "%", 0, 100, 10),
                "intake_flow": Sensor("S4", "Intake Flow", "m3/s", 0, 1, 0),
                "transfer_flow": Sensor("S5", "Transfer Flow", "m3/s", 0, 1, 0),
            },
        )


# --------------------------------------------------
# Atomic sensor refresh tests
# --------------------------------------------------


def test_atomic_sensor_refresh_when_reading_invalid():
    plant = WaterTreatmentPlant.create_default()

    values_before = {
        key: sensor.value for key, sensor in plant.sensors.items()
    }
    timestamps_before = {
        key: sensor.timestamp for key, sensor in plant.sensors.items()
    }

    with pytest.raises(ValueError):
        plant.refresh_sensors(intake_flow_m3_per_second=999.0)

    for key, sensor in plant.sensors.items():
        assert sensor.value == values_before[key]
        assert sensor.timestamp == timestamps_before[key]


def test_atomic_sensor_refresh_when_required_sensor_missing():
    plant = WaterTreatmentPlant.create_default()

    values_before = {
        key: sensor.value for key, sensor in plant.sensors.items()
    }
    del plant.sensors["intake_flow"]

    with pytest.raises(ValueError):
        plant.refresh_sensors()

    for key, sensor in plant.sensors.items():
        assert sensor.value == values_before[key]


def test_atomic_sensor_refresh_rejects_non_finite_flow_reading():
    plant = WaterTreatmentPlant.create_default()

    values_before = {
        key: sensor.value for key, sensor in plant.sensors.items()
    }

    with pytest.raises(ValueError):
        plant.refresh_sensors(
            intake_flow_m3_per_second=math.inf,
            transfer_flow_m3_per_second=0.3,
        )

    for key, sensor in plant.sensors.items():
        assert sensor.value == values_before[key]


def test_successful_sensor_refresh_updates_all_readings():
    plant = WaterTreatmentPlant.create_default()

    plant.refresh_sensors(
        intake_flow_m3_per_second=0.5,
        transfer_flow_m3_per_second=0.3,
    )

    assert plant.sensors["raw_tank_level"].value == pytest.approx(80.0)
    assert plant.sensors["treatment_tank_level"].value == pytest.approx(
        100.0 / 3.0
    )
    assert plant.sensors["clean_tank_level"].value == pytest.approx(10.0)
    assert plant.sensors["intake_flow"].value == pytest.approx(0.5)
    assert plant.sensors["transfer_flow"].value == pytest.approx(0.3)


# --------------------------------------------------
# Additional simulation tests
# --------------------------------------------------


def test_faulted_transfer_pump_prevents_transfer():
    plant = WaterTreatmentPlant.create_default()
    engine = SimulationEngine(plant)

    plant.transfer_pump.trip("Seal failure")

    result = engine.step(10)

    assert result.transfer_volume_m3 == 0
    assert plant.treatment_tank.volume_m3 == pytest.approx(20.0)
    assert plant.clean_water_tank.volume_m3 == pytest.approx(10.0)


# --------------------------------------------------
# Physical flow constraint tests
# --------------------------------------------------


def test_refresh_rejects_negative_intake_flow_with_wide_sensor_range():
    plant = WaterTreatmentPlant.create_default()

    values_before = {
        key: sensor.value for key, sensor in plant.sensors.items()
    }
    timestamps_before = {
        key: sensor.timestamp for key, sensor in plant.sensors.items()
    }

    with pytest.raises(ValueError):
        plant.refresh_sensors(
            intake_flow_m3_per_second=-0.1,
            transfer_flow_m3_per_second=0.3,
        )

    for key, sensor in plant.sensors.items():
        assert sensor.value == values_before[key]
        assert sensor.timestamp == timestamps_before[key]


def test_refresh_rejects_intake_flow_above_rated_flow_with_wide_sensor_range():
    plant = WaterTreatmentPlant.create_default()

    values_before = {
        key: sensor.value for key, sensor in plant.sensors.items()
    }
    timestamps_before = {
        key: sensor.timestamp for key, sensor in plant.sensors.items()
    }

    with pytest.raises(ValueError):
        plant.refresh_sensors(
            intake_flow_m3_per_second=0.6,
            transfer_flow_m3_per_second=0.3,
        )

    for key, sensor in plant.sensors.items():
        assert sensor.value == values_before[key]
        assert sensor.timestamp == timestamps_before[key]


def test_refresh_rejects_negative_transfer_flow():
    plant = WaterTreatmentPlant.create_default()

    values_before = {
        key: sensor.value for key, sensor in plant.sensors.items()
    }
    timestamps_before = {
        key: sensor.timestamp for key, sensor in plant.sensors.items()
    }

    with pytest.raises(ValueError):
        plant.refresh_sensors(
            intake_flow_m3_per_second=0.5,
            transfer_flow_m3_per_second=-0.1,
        )

    for key, sensor in plant.sensors.items():
        assert sensor.value == values_before[key]
        assert sensor.timestamp == timestamps_before[key]


def test_refresh_rejects_transfer_flow_above_rated_flow():
    plant = WaterTreatmentPlant.create_default()

    values_before = {
        key: sensor.value for key, sensor in plant.sensors.items()
    }
    timestamps_before = {
        key: sensor.timestamp for key, sensor in plant.sensors.items()
    }

    with pytest.raises(ValueError):
        plant.refresh_sensors(
            intake_flow_m3_per_second=0.5,
            transfer_flow_m3_per_second=0.4,
        )

    for key, sensor in plant.sensors.items():
        assert sensor.value == values_before[key]
        assert sensor.timestamp == timestamps_before[key]


def test_plant_rejects_negative_initial_intake_flow():
    with pytest.raises(ValueError):
        WaterTreatmentPlant(
            raw_water_tank=Tank("T1", "Raw", 100, 10),
            treatment_tank=Tank("T2", "Treatment", 60, 10),
            clean_water_tank=Tank("T3", "Clean", 100, 10),
            intake_pump=Pump("P1", "Intake", 0.5),
            transfer_pump=Pump("P2", "Transfer", 0.3),
            sensors={
                "raw_tank_level": Sensor("S1", "Raw Level", "%", 0, 100, 10),
                "treatment_tank_level": Sensor(
                    "S2", "Treatment Level", "%", 0, 100, 100 / 6
                ),
                "clean_tank_level": Sensor("S3", "Clean Level", "%", 0, 100, 10),
                "intake_flow": Sensor("S4", "Intake Flow", "m3/s", -1, 1, -0.1),
                "transfer_flow": Sensor("S5", "Transfer Flow", "m3/s", 0, 1, 0),
            },
        )


def test_plant_rejects_initial_intake_flow_above_rated_flow():
    with pytest.raises(ValueError):
        WaterTreatmentPlant(
            raw_water_tank=Tank("T1", "Raw", 100, 10),
            treatment_tank=Tank("T2", "Treatment", 60, 10),
            clean_water_tank=Tank("T3", "Clean", 100, 10),
            intake_pump=Pump("P1", "Intake", 0.5),
            transfer_pump=Pump("P2", "Transfer", 0.3),
            sensors={
                "raw_tank_level": Sensor("S1", "Raw Level", "%", 0, 100, 10),
                "treatment_tank_level": Sensor(
                    "S2", "Treatment Level", "%", 0, 100, 100 / 6
                ),
                "clean_tank_level": Sensor("S3", "Clean Level", "%", 0, 100, 10),
                "intake_flow": Sensor("S4", "Intake Flow", "m3/s", 0, 1, 0.6),
                "transfer_flow": Sensor("S5", "Transfer Flow", "m3/s", 0, 1, 0),
            },
        )


def test_plant_rejects_initial_transfer_flow_above_rated_flow():
    with pytest.raises(ValueError):
        WaterTreatmentPlant(
            raw_water_tank=Tank("T1", "Raw", 100, 10),
            treatment_tank=Tank("T2", "Treatment", 60, 10),
            clean_water_tank=Tank("T3", "Clean", 100, 10),
            intake_pump=Pump("P1", "Intake", 0.5),
            transfer_pump=Pump("P2", "Transfer", 0.3),
            sensors={
                "raw_tank_level": Sensor("S1", "Raw Level", "%", 0, 100, 10),
                "treatment_tank_level": Sensor(
                    "S2", "Treatment Level", "%", 0, 100, 100 / 6
                ),
                "clean_tank_level": Sensor("S3", "Clean Level", "%", 0, 100, 10),
                "intake_flow": Sensor("S4", "Intake Flow", "m3/s", 0, 1, 0),
                "transfer_flow": Sensor("S5", "Transfer Flow", "m3/s", 0, 1, 0.4),
            },
        )


def test_refresh_accepts_wide_sensor_range_within_physical_limits():
    plant = WaterTreatmentPlant.create_default()

    plant.sensors["intake_flow"] = Sensor(
        "S4", "Intake Flow", "m3/s", -1.0, 1.0, 0.0
    )
    plant.sensors["transfer_flow"] = Sensor(
        "S5", "Transfer Flow", "m3/s", -1.0, 1.0, 0.0
    )

    plant.refresh_sensors(
        intake_flow_m3_per_second=0.5,
        transfer_flow_m3_per_second=0.3,
    )

    assert plant.sensors["intake_flow"].value == pytest.approx(0.5)
    assert plant.sensors["transfer_flow"].value == pytest.approx(0.3)
