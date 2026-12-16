"""Industrial equipment and pump operating states."""

import math
from dataclasses import dataclass
from enum import StrEnum


class EquipmentState(StrEnum):
    STOPPED = "stopped"
    RUNNING = "running"
    FAULTED = "faulted"


@dataclass(slots=True)
class Pump:
    """Represents an industrial water transfer pump."""

    equipment_id: str
    name: str
    rated_flow_m3_per_second: float
    state: EquipmentState = EquipmentState.STOPPED
    fault_reason: str | None = None

    def __post_init__(self) -> None:
        if not self.equipment_id.strip():
            raise ValueError("Equipment ID cannot be empty.")

        if not self.name.strip():
            raise ValueError("Equipment name cannot be empty.")

        if (
            not math.isfinite(self.rated_flow_m3_per_second)
            or self.rated_flow_m3_per_second <= 0
        ):
            raise ValueError("Pump rated flow must be positive and finite.")

        if not isinstance(self.state, EquipmentState):
            raise ValueError("Equipment state must be a valid EquipmentState value.")

        if self.state == EquipmentState.FAULTED:
            if not self.fault_reason or not self.fault_reason.strip():
                raise ValueError(
                    "A faulted pump must have a meaningful fault reason."
                )

    @property
    def is_running(self) -> bool:
        return self.state == EquipmentState.RUNNING

    def start(self) -> None:
        """Start the pump unless it is faulted."""

        if self.state == EquipmentState.FAULTED:
            raise RuntimeError(
                f"Cannot start {self.name}: equipment is faulted."
            )

        self.state = EquipmentState.RUNNING

    def stop(self) -> None:
        """Stop the pump."""

        if self.state == EquipmentState.FAULTED:
            raise RuntimeError(
                f"Cannot normally stop {self.name}: reset its fault first."
            )

        self.state = EquipmentState.STOPPED

    def trip(self, reason: str) -> None:
        """Trip the pump following an equipment fault."""

        if not reason or not reason.strip():
            raise ValueError("Fault reason cannot be empty or whitespace.")

        self.state = EquipmentState.FAULTED
        self.fault_reason = reason

    def reset(self) -> None:
        """Reset a faulted pump to its stopped state."""

        if self.state != EquipmentState.FAULTED:
            raise RuntimeError("Only faulted equipment can be reset.")

        self.state = EquipmentState.STOPPED
        self.fault_reason = None
