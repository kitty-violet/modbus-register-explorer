"""Register type inference heuristics.

The goal is to provide useful candidates, not certainty. Industrial register
maps vary by vendor, firmware version, and documentation convention.
"""

from __future__ import annotations

import math
import string
import struct
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

from .models import InferenceCandidate, RegisterObservation

WORD_ORDERS = ("ABCD", "CDAB", "BADC", "DCBA")


@dataclass(frozen=True)
class AddressSeries:
    address: int
    values: list[int]


def infer_observations(samples: list[dict[int, int]]) -> list[RegisterObservation]:
    """Infer candidate types for each observed register address."""

    if not samples:
        return []

    addresses = sorted({address for sample in samples for address in sample})
    series_by_address = {
        address: [sample[address] for sample in samples if address in sample]
        for address in addresses
    }

    observations: list[RegisterObservation] = []
    for address in addresses:
        values = series_by_address[address]
        candidates = _single_register_candidates(address, values)

        next_values = series_by_address.get(address + 1)
        if next_values:
            candidates.extend(_double_register_candidates(address, values, next_values))
            ascii_candidate = _ascii_candidate(address, values, next_values)
            if ascii_candidate:
                candidates.append(ascii_candidate)

        candidates.sort(key=lambda item: (-item.confidence, item.type_name, item.byte_order or ""))
        observations.append(
            RegisterObservation(
                address=address,
                values=values,
                candidates=candidates,
                bit_flags=_active_bits(values),
            )
        )

    return observations


def _single_register_candidates(address: int, values: list[int]) -> list[InferenceCandidate]:
    candidates: list[InferenceCandidate] = []
    if not values:
        return candidates

    unique_count = len(set(values))
    stable = unique_count == 1
    small_range = max(values) - min(values) <= 1000

    candidates.append(
        InferenceCandidate(
            type_name="uint16",
            address=address,
            width=1,
            confidence=_clamp(0.62 + (0.12 if small_range else 0.0) + (0.08 if stable else 0.0)),
            value_preview=_preview(values),
            evidence=[
                "all samples fit unsigned 16-bit range",
                "single-register interpretation",
            ],
        )
    )

    signed_values = [_to_int16(value) for value in values]
    signed_has_signal = any(value >= 0x8000 for value in values)
    signed_small = max(signed_values) - min(signed_values) <= 1000
    candidates.append(
        InferenceCandidate(
            type_name="int16",
            address=address,
            width=1,
            confidence=_clamp(
                0.48
                + (0.20 if signed_has_signal else 0.0)
                + (0.10 if signed_small else 0.0)
                + (0.05 if stable else 0.0)
            ),
            value_preview=_preview(signed_values),
            evidence=[
                "register can be interpreted as signed 16-bit",
                "values above 32767 suggest negative signed values" if signed_has_signal else "no sign bit observed",
            ],
        )
    )

    active = _active_bits(values)
    if active:
        density = len(active) / 16
        density_score = min(0.25, density * 1.3) if density <= 0.5 else max(0.0, (1.0 - density) * 0.2)
        confidence = 0.38 + density_score
        if unique_count <= 8:
            confidence += 0.12
        flag_evidence = (
            "low cardinality values are common for packed flags"
            if unique_count <= 8
            else "multiple flag combinations observed"
        )
        candidates.append(
            InferenceCandidate(
                type_name="bit_flags",
                address=address,
                width=1,
                confidence=_clamp(confidence),
                value_preview=", ".join(f"bit{bit}" for bit in active[:8]),
                evidence=[
                    f"{len(active)} bit position(s) observed high",
                    flag_evidence,
                ],
            )
        )

    return candidates


def _double_register_candidates(
    address: int,
    high_words: list[int],
    low_words: list[int],
) -> list[InferenceCandidate]:
    candidates: list[InferenceCandidate] = []
    pair_count = min(len(high_words), len(low_words))
    if pair_count == 0:
        return candidates

    highs = high_words[:pair_count]
    lows = low_words[:pair_count]

    for order in WORD_ORDERS:
        uint_values = [_decode_uint32(high, low, order) for high, low in zip(highs, lows, strict=True)]
        int_values = [_to_int32(value) for value in uint_values]
        float_values = [_decode_float32(high, low, order) for high, low in zip(highs, lows, strict=True)]

        uint_score = _score_32bit_integer(uint_values, signed=False) * 0.82
        int_score = _score_32bit_integer(int_values, signed=True) * 0.82
        float_score = _score_float32(float_values) * 0.9

        candidates.append(
            InferenceCandidate(
                type_name="uint32",
                address=address,
                width=2,
                byte_order=order,
                confidence=uint_score,
                value_preview=_preview(uint_values),
                evidence=[
                    "two-register unsigned 32-bit candidate",
                    f"decoded with byte/word order {order}",
                ],
            )
        )
        candidates.append(
            InferenceCandidate(
                type_name="int32",
                address=address,
                width=2,
                byte_order=order,
                confidence=int_score,
                value_preview=_preview(int_values),
                evidence=[
                    "two-register signed 32-bit candidate",
                    f"decoded with byte/word order {order}",
                ],
            )
        )
        candidates.append(
            InferenceCandidate(
                type_name="float32",
                address=address,
                width=2,
                byte_order=order,
                confidence=float_score,
                value_preview=_preview([_format_float(value) for value in float_values]),
                evidence=[
                    "two-register IEEE-754 float candidate",
                    f"decoded with byte/word order {order}",
                    "finite, human-scale values score higher",
                ],
            )
        )

    return candidates


def _ascii_candidate(address: int, first_words: list[int], second_words: list[int]) -> InferenceCandidate | None:
    pair_count = min(len(first_words), len(second_words))
    if pair_count == 0:
        return None

    texts = []
    printable_scores = []
    for first, second in zip(first_words[:pair_count], second_words[:pair_count], strict=True):
        raw = bytes(
            [
                (first >> 8) & 0xFF,
                first & 0xFF,
                (second >> 8) & 0xFF,
                second & 0xFF,
            ]
        )
        text = raw.rstrip(b"\x00").decode("latin1", errors="ignore")
        texts.append(text)
        printable_scores.append(_printable_ratio(text))

    average_score = sum(printable_scores) / len(printable_scores)
    if average_score < 0.65:
        return None

    common_text = Counter(texts).most_common(1)[0][0]
    return InferenceCandidate(
        type_name="ascii",
        address=address,
        width=2,
        confidence=_clamp(0.52 + average_score * 0.43),
        value_preview=repr(common_text),
        evidence=[
            "two adjacent registers decode to mostly printable characters",
            f"average printable ratio {average_score:.2f}",
        ],
    )


def _decode_uint32(first: int, second: int, order: str) -> int:
    data = _ordered_bytes(first, second, order)
    return int.from_bytes(data, "big", signed=False)


def _decode_float32(first: int, second: int, order: str) -> float:
    data = _ordered_bytes(first, second, order)
    return struct.unpack(">f", data)[0]


def _ordered_bytes(first: int, second: int, order: str) -> bytes:
    a = (first >> 8) & 0xFF
    b = first & 0xFF
    c = (second >> 8) & 0xFF
    d = second & 0xFF
    mapping = {"A": a, "B": b, "C": c, "D": d}
    return bytes(mapping[item] for item in order)


def _to_int16(value: int) -> int:
    return value - 0x10000 if value & 0x8000 else value


def _to_int32(value: int) -> int:
    return value - 0x100000000 if value & 0x80000000 else value


def _active_bits(values: Iterable[int]) -> list[int]:
    mask = 0
    for value in values:
        mask |= value
    return [bit for bit in range(16) if mask & (1 << bit)]


def _score_32bit_integer(values: list[int], *, signed: bool) -> float:
    if not values:
        return 0.0
    unique = len(set(values))
    absolute_max = max(abs(value) for value in values)
    changes = sum(1 for left, right in pairwise(values) if left != right)
    score = 0.35
    if absolute_max <= 10_000_000:
        score += 0.22
    if absolute_max <= 100_000:
        score += 0.12
    if unique <= max(3, len(values) // 2 + 1):
        score += 0.10
    if changes:
        score += 0.06
    if signed and any(value < 0 for value in values):
        score += 0.18
    return _clamp(score)


def _score_float32(values: list[float]) -> float:
    if not values:
        return 0.0
    finite_values = [value for value in values if math.isfinite(value)]
    if len(finite_values) != len(values):
        return 0.05

    absolute_max = max(abs(value) for value in values)
    absolute_min = min(abs(value) for value in values if value != 0) if any(values) else 0.0
    fractional_count = sum(1 for value in values if abs(value - round(value)) > 1e-5)

    score = 0.25
    if 1e-6 <= absolute_min <= 1e9 or absolute_max == 0:
        score += 0.14
    if absolute_max <= 1e6:
        score += 0.20
    if absolute_max <= 10_000:
        score += 0.15
    if fractional_count:
        score += 0.18
    if len(set(round(value, 6) for value in values)) <= max(3, len(values) // 2 + 1):
        score += 0.05
    return _clamp(score)


def _printable_ratio(text: str) -> float:
    if not text:
        return 0.0
    printable = set(string.printable)
    return sum(1 for char in text if char in printable and char not in "\x0b\x0c\r\n\t") / len(text)


def _preview(values: list[object], limit: int = 4) -> str:
    if not values:
        return ""
    shown = ", ".join(str(value) for value in values[:limit])
    if len(values) > limit:
        return f"{shown}, ..."
    return shown


def _format_float(value: float) -> str:
    if not math.isfinite(value):
        return str(value)
    if value == 0:
        return "0"
    if abs(value) < 0.001 or abs(value) >= 1_000_000:
        return f"{value:.3e}"
    return f"{value:.6g}"


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, round(value, 3)))
