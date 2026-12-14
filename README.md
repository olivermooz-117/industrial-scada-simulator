# Industrial SCADA Simulator

A portfolio-grade industrial SCADA simulation platform
focused on a simulated water treatment facility.

## Overview

The project models a simplified industrial water treatment
process with virtual equipment, industrial sensors and
a deterministic simulation engine.

The long-term objective is to demonstrate industrial
communication, telemetry acquisition, fault detection,
monitoring and software reliability engineering.

## Current development status

| Milestone | Description | Status |
|---|---|---|
| M1 | Industrial simulation foundation | In progress |
| M2 | Modbus TCP communication | Planned |
| M3 | SCADA data acquisition | Planned |
| M4 | Alarm and event management | Planned |
| M5 | Monitoring dashboard | Planned |
| M6 | Reliability engineering | Planned |
| M7 | Deployment and documentation | Planned |

## Technology

- Python 3.12+
- pytest
- Modbus TCP (planned)
- FastAPI (planned)
- React and TypeScript (planned)
- PostgreSQL (planned)
- Docker (planned)

## M1 Features

- Industrial sensor validation
- Pump operating-state management
- Water tank capacity enforcement
- Water treatment facility composition
- Deterministic process simulation
- Water conservation validation
- Automated unit tests

## Architecture

See [M1 Simulation Foundation](docs/architecture/m1-simulation-foundation.md).

## Development setup

Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install development dependencies:

```bash
pip install -e ".[dev]"
```

Run tests:

```bash
pytest
```

Run tests with coverage:

```bash
pytest --cov=scada_simulator --cov-report=term-missing
```

## Safety disclaimer

This project is a software simulation for educational
and portfolio purposes. It is not designed or certified
for controlling real industrial equipment.

## License

MIT

## Quick start – run a short simulation

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# Run the unit tests
pytest

# Run a short deterministic demo (uses SimulatedClock)
python examples/run_short_simulation.pymkdir -p src/scada_simulator/time
cat > src/scada_simulator/time/__init__.py << 'EOF'
"""Simulation clock abstractions."""

from scada_simulator.time.clock import Clock, RealClock, SimulatedClock

__all__ = ["Clock", "RealClock", "SimulatedClock"]
