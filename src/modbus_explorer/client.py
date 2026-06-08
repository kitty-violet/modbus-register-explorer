"""Small read-only adapter around pymodbus' Modbus TCP client."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from .models import RegisterArea


class ReadOnlyModbusClient(Protocol):
    """Protocol used by the scanner and tests."""

    def connect(self) -> bool: ...

    def close(self) -> None: ...

    def read_registers(self, area: RegisterArea | str, address: int, count: int, unit_id: int) -> list[int]: ...


@dataclass
class PymodbusTcpClientAdapter:
    """Read-only Modbus TCP client.

    Imports pymodbus lazily so tests for inference/reporting do not require a
    live Modbus stack. The adapter handles the pymodbus 3.x slave/unit keyword
    rename where possible.
    """

    host: str
    port: int = 502
    timeout: float = 3.0

    def __post_init__(self) -> None:
        try:
            from pymodbus.client import ModbusTcpClient
        except ImportError as exc:  # pragma: no cover - exercised by CLI users without dependency
            raise RuntimeError(
                "pymodbus is required for live scans. Install with `pip install modbus-register-explorer`."
            ) from exc

        self._client = ModbusTcpClient(host=self.host, port=self.port, timeout=self.timeout)

    def connect(self) -> bool:
        return bool(self._client.connect())

    def close(self) -> None:
        self._client.close()

    def read_registers(self, area: RegisterArea | str, address: int, count: int, unit_id: int) -> list[int]:
        area_value = area.value if isinstance(area, RegisterArea) else area
        if area_value == RegisterArea.HOLDING.value:
            reader_name = "read_holding_registers"
        elif area_value == RegisterArea.INPUT.value:
            reader_name = "read_input_registers"
        else:
            raise ValueError(f"Unsupported register area: {area}")

        reader = getattr(self._client, reader_name)
        response = self._call_reader(reader, address=address, count=count, unit_id=unit_id)
        if hasattr(response, "isError") and response.isError():
            raise RuntimeError(str(response))
        registers = getattr(response, "registers", None)
        if not isinstance(registers, Sequence):
            raise RuntimeError(f"Modbus response did not include registers: {response!r}")
        return [int(value) & 0xFFFF for value in registers]

    @staticmethod
    def _call_reader(reader: object, *, address: int, count: int, unit_id: int) -> object:
        for unit_keyword in ("slave", "unit"):
            try:
                return reader(address=address, count=count, **{unit_keyword: unit_id})  # type: ignore[misc]
            except TypeError:
                continue
        return reader(address=address, count=count)  # type: ignore[misc]
