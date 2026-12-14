"""Tank capacity and volume operations."""

import math
import pytest
from scada_simulator.domain import Tank


def test_tank_level_percentage():
    tank = Tank("T1", "Raw Water", 100, 40)
    assert tank.level_percent == 40


def test_tank_add_and_remove():
    tank = Tank("T1", "Raw Water", 100, 40)
    assert tank.add_water(20) == 20
    assert tank.volume_m3 == 60
    assert tank.remove_water(15) == 15
    assert tank.volume_m3 == 45


def test_tank_respects_capacity_and_zero():
    tank = Tank("T1", "Raw Water", 100, 95)
    assert tank.add_water(20) == 5
    assert tank.volume_m3 == 100
    tank2 = Tank("T2", "Empty", 50, 3)
    assert tank2.remove_water(10) == 3
    assert tank2.volume_m3 == 0


def test_tank_rejects_invalid_construction():
    with pytest.raises(ValueError):
        Tank("T1", "Raw", 0, 0)
    with pytest.raises(ValueError):
        Tank("T1", "Raw", 100, -1)
    with pytest.raises(ValueError):
        Tank("T1", "Raw", 100, 150)
