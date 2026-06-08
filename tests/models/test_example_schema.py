from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "examples" / "sample_scan.json"
ALLOWED_TYPES = {
    "uint16",
    "int16",
    "uint32",
    "int32",
    "float32",
    "ascii",
    "bit_flags",
}
ALLOWED_TABLES = {"holding", "input"}
ALLOWED_ORDERS = {"ABCD", "CDAB", "BADC", "DCBA"}


def test_sample_scan_uses_documented_model_shape() -> None:
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))

    assert sample["request"]["area"] in ALLOWED_TABLES
    assert sample["request"]["host"] == "192.0.2.10"
    assert sample["samples"]
    assert sample["observations"]
    assert sample["warnings"] == []
    assert sample["errors"] == []

    for scan_sample in sample["samples"]:
        for register in scan_sample["values"]:
            assert isinstance(register["address"], int)
            assert isinstance(register["value"], int)
            assert 0 <= register["value"] <= 0xFFFF

    for observation in sample["observations"]:
        assert isinstance(observation["address"], int)
        assert all(0 <= raw <= 0xFFFF for raw in observation["values"])
        assert observation["candidates"]
        for candidate in observation["candidates"]:
            assert candidate["type_name"] in ALLOWED_TYPES
            assert 0.0 <= candidate["confidence"] <= 1.0


def test_thirty_two_bit_samples_include_order_metadata() -> None:
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))

    wide_registers = [
        candidate
        for observation in sample["observations"]
        for candidate in observation["candidates"]
        if candidate["type_name"] in {"uint32", "int32", "float32"}
    ]

    assert wide_registers
    for candidate in wide_registers:
        assert candidate["byte_order"] in ALLOWED_ORDERS
        assert candidate["width"] >= 2
