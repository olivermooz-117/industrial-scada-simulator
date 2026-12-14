"""Sensor construction, validation and update behaviour."""

import math
from datetime import datetime, timezone

import pytest

from scada_simulator.domain import Sensor
from scada_simulator.time import SimulatedClock


def test_sensor_initialisation():
    sensor = Sensor("SENSOR-TEST", "Tank Level", "%", 0, 100, 50)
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


def test_sensor_failed_update_preserves_timestamp():
    clock = SimulatedClock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    sensor = Sensor("S1", "Pressure", "bar", 0, 10, 5, _clock=clock)
    previous = sensor.timestamp
    with pytest.raises(ValueError):
        sensor.update(math.nan)
    assert sensor.timestamp == previous


def test_sensor_accepts_explicit_timestamp():
    ts = datetime(2026, 3, 15, 12, 0, tzinfo=timezone.utc)
    sensor = Sensor("S1", "Level", "%", 0, 100, 40)
    sensor.update(42.0, at=ts)
    assert sensor.timestamp == ts
