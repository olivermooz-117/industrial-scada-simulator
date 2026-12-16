"""Pump state machine."""

import pytest

from scada_simulator.domain import EquipmentState, Pump


def test_pump_start_stop_cycle():
    pump = Pump("P1", "Intake", 0.5)
    pump.start()
    assert pump.state == EquipmentState.RUNNING
    pump.stop()
    assert pump.state == EquipmentState.STOPPED


def test_faulted_pump_behaviour():
    pump = Pump("P1", "Intake", 0.5)
    pump.trip("Motor overheating")
    assert pump.state == EquipmentState.FAULTED
    with pytest.raises(RuntimeError):
        pump.start()
    with pytest.raises(RuntimeError):
        pump.stop()
    pump.reset()
    assert pump.state == EquipmentState.STOPPED
    assert pump.fault_reason is None
