from __future__ import annotations

import pytest

from modbus_explorer.models import RegisterArea, ScanRequest
from modbus_explorer.scanner import scan_registers


class FakeClient:
    def __init__(self, values: dict[int, int], fail_once_at: int | None = None) -> None:
        self.values = values
        self.fail_once_at = fail_once_at
        self.connected = False
        self.calls: list[tuple[str, int, int, int]] = []

    def connect(self) -> bool:
        self.connected = True
        return True

    def close(self) -> None:
        self.connected = False

    def read_registers(self, area: RegisterArea | str, address: int, count: int, unit_id: int) -> list[int]:
        self.calls.append((str(area), address, count, unit_id))
        if self.fail_once_at == address:
            self.fail_once_at = None
            raise RuntimeError("temporary failure")
        return [self.values.get(address + offset, 0) for offset in range(count)]


def test_scanner_reads_batches_and_retries() -> None:
    client = FakeClient({0: 1, 1: 2, 2: 3, 3: 4}, fail_once_at=2)
    request = ScanRequest(host="127.0.0.1", start=0, count=4, batch_size=2, retries=1)

    result = scan_registers(client, request)

    assert result.ok
    assert len(result.samples) == 1
    assert [register.value for register in result.samples[0].values] == [1, 2, 3, 4]
    assert client.calls == [
        ("holding", 0, 2, 1),
        ("holding", 2, 2, 1),
        ("holding", 2, 2, 1),
    ]
    assert result.observations


def test_scanner_collects_read_errors_without_crashing() -> None:
    client = FakeClient({})
    client.read_registers = lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("offline"))  # type: ignore[method-assign]
    request = ScanRequest(host="127.0.0.1", start=0, count=2, batch_size=2, retries=0)

    result = scan_registers(client, request)

    assert not result.ok
    assert "offline" in result.errors[0]
    assert result.warnings


def test_scanner_rejects_clients_with_write_methods_before_connecting() -> None:
    class UnsafeClient(FakeClient):
        def write_register(self, *_args, **_kwargs) -> None:
            raise AssertionError("scanner must never write")

    client = UnsafeClient({})
    request = ScanRequest(host="127.0.0.1", start=0, count=1)

    with pytest.raises(RuntimeError, match="Read-only boundary violation"):
        scan_registers(client, request)

    assert not client.connected
