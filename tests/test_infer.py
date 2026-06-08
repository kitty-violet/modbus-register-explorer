from __future__ import annotations

import struct

from modbus_explorer.infer import infer_observations


def test_infers_int16_and_uint16_candidates() -> None:
    observations = infer_observations([{0: 0xFFFE}, {0: 0xFFFF}])

    first = observations[0]
    candidate_names = {candidate.type_name for candidate in first.candidates}

    assert "int16" in candidate_names
    assert "uint16" in candidate_names
    assert first.best_candidate is not None
    assert first.best_candidate.type_name == "int16"


def test_infers_float32_with_byte_order_candidates() -> None:
    raw = struct.pack(">f", 12.5)
    first = int.from_bytes(raw[:2], "big")
    second = int.from_bytes(raw[2:], "big")

    observations = infer_observations([{10: first, 11: second}, {10: first, 11: second}])
    at_10 = next(item for item in observations if item.address == 10)
    float_candidates = [
        candidate
        for candidate in at_10.candidates
        if candidate.type_name == "float32" and candidate.byte_order == "ABCD"
    ]

    assert float_candidates
    assert float_candidates[0].confidence >= 0.7
    assert "12.5" in float_candidates[0].value_preview


def test_infers_ascii_from_adjacent_registers() -> None:
    observations = infer_observations([{20: 0x504D, 21: 0x5031}, {20: 0x504D, 21: 0x5031}])
    at_20 = next(item for item in observations if item.address == 20)

    ascii_candidates = [candidate for candidate in at_20.candidates if candidate.type_name == "ascii"]

    assert ascii_candidates
    assert "PMP1" in ascii_candidates[0].value_preview


def test_bit_flags_list_active_bits() -> None:
    observations = infer_observations([{30: 0b0001}, {30: 0b0101}, {30: 0b1001}])

    assert observations[0].bit_flags == [0, 2, 3]
    assert any(candidate.type_name == "bit_flags" for candidate in observations[0].candidates)
