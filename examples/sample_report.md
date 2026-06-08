# Modbus Register Explorer Report

Generated: 2026-06-06T09:00:00+00:00

## Scan

- Endpoint: `192.0.2.10:502`
- Unit ID: `1`
- Area: `holding`
- Address range: `40000..40011`
- Samples: `2`
- Batch size: `120`

## Status

Warnings:
- None

Errors:
- None

## Safety

- Mode: read-only Modbus TCP register reads.
- No write operations are implemented or performed.
- Use only on authorized networks and devices.

## Inferred Registers

| Address | Values | Best candidate | Confidence | Preview | Active bits |
|---:|---|---|---:|---|---|
| 40000 | 1234 1235 | uint16 | 0.74 | 1234, 1235 | 0, 1, 4, 6, 7, 10 |
| 40001 | 65530 65531 | int16 | 0.78 | -6, -5 | 0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15 |
| 40002 | 16825 16825 | float32/ABCD | 0.87 | 23.125, 23.125 | 0, 3, 4, 5, 7, 8, 14 |
| 40010 | 5 5 | bit_flags | 0.66 | bit0, bit2 | 0, 2 |


> Inference results are candidates for engineering review, not proof of device semantics.