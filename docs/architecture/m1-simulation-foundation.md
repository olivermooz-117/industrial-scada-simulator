# M1: Industrial Simulation Foundation

## 1. Purpose

M1 establishes the domain model and deterministic simulation
engine for a simulated water treatment facility.

The simulation is intended for educational and portfolio
demonstration purposes. It is not a real industrial control
system and must not be connected to production equipment.

## 2. Facility model

The initial facility contains:

- Raw water storage tank
- Raw water intake pump
- Treatment tank
- Treatment transfer pump
- Clean water storage tank

## 3. Domain components

### Sensor

A sensor represents a measured physical quantity.

Each sensor has:

- Unique identifier
- Human-readable name
- Engineering unit
- Minimum and maximum permitted readings
- Current measurement
- UTC measurement timestamp

Sensor configuration is validated at construction:

- Sensor ID, name and unit cannot be empty or whitespace.
- Minimum and maximum values must be finite, with minimum less than maximum.
- Initial readings must be finite and within range.

Readings are updated through `update()`, which validates the proposed
reading before mutating the sensor. A failed update leaves both the
previous value and the UTC timestamp unchanged.

### Pump

A pump has three operating states:

- STOPPED
- RUNNING
- FAULTED

State transitions:

- STOPPED -> RUNNING via `start()`. Rejected when faulted.
- RUNNING -> STOPPED via `stop()`. Rejected when faulted; a faulted pump
  must be reset instead.
- Any state -> FAULTED via `trip(reason)`, which requires a meaningful,
  non-empty fault reason.
- FAULTED -> STOPPED via `reset()`. Only faulted pumps can be reset, and
  reset clears the fault reason.

A faulted pump cannot start and cannot be normally stopped.

### Tank

A tank tracks:

- Storage capacity in cubic metres
- Current water volume
- Calculated fill percentage

Validation:

- Tank ID and name cannot be empty or whitespace.
- Capacity must be positive and finite.
- Initial volume must be finite and between zero and capacity.

Operations:

- `add_water(volume)` accepts non-negative finite volumes, limited by the
  remaining capacity, and returns the accepted volume.
- `remove_water(volume)` accepts non-negative finite volumes, limited by
  the available volume, and returns the removed volume.

Tank volume can never exceed capacity or fall below zero through
supported operations.

### Water treatment plant

The plant composes the tanks, pumps and sensors into a single facility
model.

Plant configuration is validated during initialisation:

- Tank IDs are unique.
- Pump IDs are unique.
- All required sensor keys are present.
- Sensor IDs are unique.
- Initial tank level sensor readings are consistent with the tank levels.

Invalid user-provided sensor configurations are not silently replaced.

### Atomic sensor refresh

`refresh_sensors()` synchronises sensor readings with physical plant
state atomically:

1. All required sensor keys are validated before any mutation.
2. All proposed readings are validated before any sensor is updated.
3. If one reading is invalid, no sensor value or timestamp changes.
4. Missing sensors produce a clear, descriptive exception.
5. A successful refresh updates all readings consistently.

### Sensor engineering-unit contracts

Each required sensor has a fixed engineering unit and must cover its
complete required operating range. The configured minimum may be below
zero and the configured maximum may exceed the required maximum, but the
permitted range must include the full required range:

| Sensor key | Required unit | Required operating range |
|---|---|---|
| raw_tank_level | % | 0–100 |
| treatment_tank_level | % | 0–100 |
| clean_tank_level | % | 0–100 |
| intake_flow | m3/s | 0 to intake pump rated flow |
| transfer_flow | m3/s | 0 to transfer pump rated flow |

A sensor's **measurement range** is the range it is configured to report
(min_value to max_value). A sensor's **physical operating range** is the
range of physically meaningful values for the plant (for example, flow
cannot be negative and cannot exceed the associated pump's rated flow).

These contracts are validated during plant initialisation. Invalid
configurations raise a descriptive `ValueError` and are never silently
replaced.

During `refresh_sensors()`, every proposed reading must satisfy both:

1. The sensor's configured measurement range, and
2. The physical operating range.

If any reading fails either check, no sensor value or timestamp changes.

### Simulation engine

The engine advances the process using an explicit
simulation time interval.

Water transfer is limited by:

- Pump rated flow
- Simulation interval
- Available source volume
- Available destination capacity

The engine reports actual transferred volume and flow.

## 4. Water conservation

During M1, water is transferred between internal tanks.
No water is created or destroyed by the simulation.

The total water volume should remain constant:

raw tank + treatment tank + clean tank = total water

### Protective interlocks

Before moving any water in a cycle, the engine checks each running
pump and trips it (state `FAULTED`, with a fault reason) when:

- its source tank is empty (dry-run protection), or
- its destination tank is full (high-high level protection).

A pump that trips moves no water in that cycle. Each trip is reported
once, in `SimulationStep.trips`, as a `PumpTrip` with the equipment ID,
reason and the timestamp at the start of the cycle. The pump stays
faulted until it is reset explicitly. Trips on one pump do not affect
the other. `PumpTrip` is the natural source of events for M4 alarms.

### Snapshots

`WaterTreatmentPlant.snapshot()` returns tanks, pumps, sensors and total
volume as plain dictionaries, and `SimulationEngine.snapshot()` adds
simulation time and the list of active pump faults. The result contains
only JSON-compatible types and is a copy, so later steps do not change
it. This is the single read interface for the M2 Modbus server and the
M3 data-acquisition layer.

## 5. Simplifications and limitations

M1 does not yet model:

- Chemical treatment
- Filtration efficiency
- Pressure dynamics
- Fluid turbulence
- Pump curves
- PLC register communication
- Modbus TCP
- Certified industrial safety interlocks (only simple dry-run and
  high-high level trips are modelled)

The treatment tank currently represents a process storage
stage. Water transfer does not imply chemical purification.

## 6. Future architecture

M2 will introduce a virtual PLC and Modbus TCP communication.

M3 will introduce SCADA data acquisition.

M4 will introduce alarms and event management.

M5 will introduce the monitoring dashboard.
