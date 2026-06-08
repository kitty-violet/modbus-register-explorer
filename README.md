# Modbus Register Explorer

Modbus Register Explorer is a Python 3.11+ command line tool for safely mapping
Modbus TCP registers on authorized devices. It performs read-only scans of
holding registers and input registers, infers likely value types, and exports
operator-friendly reports.

## Safety Boundary

This project is intentionally read-only.

- It only uses Modbus read operations for holding and input registers.
- It does not write registers, coils, device configuration, firmware, or files.
- It must only be used on networks and devices where you have explicit
  authorization.
- It is designed for discovery and documentation, not control or actuation.

Industrial networks can be fragile. Start with small ranges, use conservative
timeouts, and coordinate scans with the site owner or operations team.

## Features

- Modbus TCP scan workflow from the CLI.
- Holding register and input register support.
- Type inference for `uint16`, `int16`, `uint32`, `int32`, `float32`, `ascii`,
  and bit flags.
- 32-bit word and byte order handling: `ABCD`, `CDAB`, `BADC`, and `DCBA`.
- Rich terminal tables plus machine-readable JSON and CSV.
- Markdown and HTML reports for handoff documentation.
- Example outputs under `examples/` for integration and documentation work.

## Installation

Clone the repository, then install it in editable mode:

```powershell
git clone https://github.com/kitty-violet/modbus-register-explorer.git
cd modbus-register-explorer
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

For development:

```powershell
python -m pip install -e ".[dev]"
python -m pytest
```

## CLI Usage

Scan a small holding-register range and show a Rich table:

```powershell
modbus-explorer scan 192.0.2.10 --unit-id 1 --area holding --start 0 --count 32
```

Scan input registers and write JSON:

```powershell
modbus-explorer scan 192.0.2.10 --unit-id 1 --area input --start 30000 --count 64 --out scan.json
```

Export a Markdown report:

```powershell
modbus-explorer scan 192.0.2.10 --unit-id 1 --area holding --start 40000 --count 128 --out report.md
```

Common options:

- `HOST`: Modbus TCP host or IP address.
- `--port`: TCP port, usually `502`.
- `--unit-id`: Modbus unit/slave identifier.
- `--area`: `holding` or `input`.
- `--start`: First register address to read.
- `--count`: Number of registers to scan.
- `--samples`: Number of sampling passes.
- `--interval`: Seconds between samples.
- `--batch-size`: Registers per Modbus request, capped at `125`.
- `--timeout`: Per-request timeout in seconds.
- `--retries`: Retries per failed batch.
- `--out`: Optional `.json`, `.csv`, `.md`, or `.html` output file path.
- `--fail-on-error`: Return exit code `2` when read errors occur.

## Output Fields

JSON exports contain the validated scan request, raw samples, inference
observations, warnings, and errors. CSV and Markdown/HTML exports use a compact
register-oriented structure:

- `address`: Register address.
- `values`: Raw 16-bit register values observed across samples.
- `best_type`: Highest-scoring candidate type for CSV exports.
- `best candidate`: Highest-scoring candidate type for reports.
- `confidence`: Candidate confidence from `0.0` to `1.0`.
- `width`: Candidate width in 16-bit registers.
- `byte_order`: `ABCD`, `CDAB`, `BADC`, or `DCBA` for 32-bit candidates.
- `preview`: Decoded candidate values for quick review.
- `bit_flags`: Active bit positions seen in the raw values.
- `evidence`: Short heuristic notes for CSV exports.

See `examples/` for JSON, CSV, Markdown, and HTML samples.

## Type Inference

Inference is heuristic. The explorer can suggest common interpretations, but it
cannot know device semantics without a vendor register map or process context.
Treat inferred values as candidates until they are verified.

Supported interpretations include:

- Unsigned and signed 16-bit integers.
- Unsigned and signed 32-bit integers.
- IEEE-754 32-bit floats.
- Printable ASCII spans.
- Bit flag summaries for packed status registers.

For 32-bit values, the scanner can evaluate the common orderings `ABCD`, `CDAB`,
`BADC`, and `DCBA`.

## Development

Run tests:

```powershell
python -m pytest
```

Run the safety-focused tests:

```powershell
python -m pytest tests/safety
```

The safety tests check that scanner/client source code does not introduce Modbus
write operations. Keep that boundary visible in code reviews.

## License

MIT. See `LICENSE`.
