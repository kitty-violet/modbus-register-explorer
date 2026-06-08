"""Batch scanning and multi-sample orchestration."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from .client import ReadOnlyModbusClient
from .infer import infer_observations
from .models import RegisterValue, ScanRequest, ScanResult, ScanSample
from .safety import assert_readonly_client


def scan_registers(client: ReadOnlyModbusClient, request: ScanRequest) -> ScanResult:
    """Read register batches and infer likely interpretations."""

    assert_readonly_client(client)

    warnings: list[str] = []
    errors: list[str] = []
    samples: list[ScanSample] = []

    connected = False
    try:
        connected = client.connect()
        if not connected:
            return ScanResult(request=request, errors=["Could not connect to Modbus TCP endpoint"])

        for sample_index in range(request.samples):
            value_map: dict[int, int] = {}
            sample_errors: list[str] = []

            for batch_start, batch_count in _batches(request.start, request.count, request.batch_size):
                batch_values = _read_with_retries(client, request, batch_start, batch_count, sample_errors)
                if batch_values is None:
                    continue
                for offset, value in enumerate(batch_values):
                    value_map[batch_start + offset] = value

            samples.append(
                ScanSample(
                    sample_index=sample_index,
                    timestamp=datetime.now(UTC),
                    values=[
                        RegisterValue(address=address, value=value)
                        for address, value in sorted(value_map.items())
                    ],
                    errors=sample_errors,
                )
            )
            errors.extend(f"sample {sample_index}: {message}" for message in sample_errors)

            if sample_index < request.samples - 1 and request.interval > 0:
                time.sleep(request.interval)
    finally:
        if connected:
            client.close()

    sample_maps = [
        {register.address: register.value for register in sample.values}
        for sample in samples
        if sample.values
    ]
    observations = infer_observations(sample_maps)
    if not observations:
        warnings.append("No register values were read; no inference candidates were generated")

    return ScanResult(
        request=request,
        samples=samples,
        observations=observations,
        warnings=warnings,
        errors=errors,
    )


def _batches(start: int, count: int, batch_size: int) -> list[tuple[int, int]]:
    batches: list[tuple[int, int]] = []
    remaining = count
    current = start
    while remaining > 0:
        size = min(batch_size, remaining)
        batches.append((current, size))
        current += size
        remaining -= size
    return batches


def _read_with_retries(
    client: ReadOnlyModbusClient,
    request: ScanRequest,
    address: int,
    count: int,
    errors: list[str],
) -> list[int] | None:
    attempts = request.retries + 1
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return client.read_registers(request.area.value, address, count, request.unit_id)
        except Exception as exc:  # noqa: BLE001 - protocol adapters raise library-specific exceptions
            last_error = exc
            if attempt < attempts:
                time.sleep(min(0.2 * attempt, 1.0))
    errors.append(f"read failed at address {address} count {count}: {last_error}")
    return None
