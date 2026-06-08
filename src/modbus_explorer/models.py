"""Data models used by the scanner, inference engine, and exporters."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class RegisterArea(StrEnum):
    """Supported read-only Modbus register areas."""

    HOLDING = "holding"
    INPUT = "input"


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class ScanRequest(BaseModel):
    """Validated scan parameters."""

    model_config = ConfigDict(use_enum_values=True)

    host: str = Field(..., min_length=1)
    port: int = Field(502, ge=1, le=65535)
    unit_id: int = Field(1, ge=0, le=247)
    area: RegisterArea = RegisterArea.HOLDING
    start: int = Field(0, ge=0, le=65535)
    count: int = Field(..., ge=1, le=65536)
    samples: int = Field(1, ge=1, le=10000)
    interval: float = Field(0.0, ge=0.0)
    batch_size: int = Field(120, ge=1, le=125)
    timeout: float = Field(3.0, gt=0.0)
    retries: int = Field(1, ge=0, le=20)

    @model_validator(mode="after")
    def validate_address_span(self) -> ScanRequest:
        if self.start + self.count > 65536:
            raise ValueError("start + count must not exceed 65536")
        return self


class RegisterValue(BaseModel):
    """A value read from a single register at a point in time."""

    address: int = Field(..., ge=0, le=65535)
    value: int = Field(..., ge=0, le=65535)


class ScanSample(BaseModel):
    """One sampling pass over a register range."""

    sample_index: int = Field(..., ge=0)
    timestamp: datetime
    values: list[RegisterValue] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)

    @field_validator("timestamp", mode="before")
    @classmethod
    def default_timezone(cls, value: datetime | str) -> datetime | str:
        if isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


class InferenceCandidate(BaseModel):
    """A possible interpretation for one or more registers."""

    type_name: str
    address: int = Field(..., ge=0, le=65535)
    width: int = Field(..., ge=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    value_preview: str
    evidence: list[str] = Field(default_factory=list)
    byte_order: Literal["ABCD", "CDAB", "BADC", "DCBA"] | None = None

    @property
    def type_label(self) -> str:
        if self.byte_order:
            return f"{self.type_name}/{self.byte_order}"
        return self.type_name


class RegisterObservation(BaseModel):
    """Observed values and inference results for a starting address."""

    address: int = Field(..., ge=0, le=65535)
    values: list[int] = Field(default_factory=list)
    candidates: list[InferenceCandidate] = Field(default_factory=list)
    bit_flags: list[int] = Field(default_factory=list)

    @property
    def best_candidate(self) -> InferenceCandidate | None:
        if not self.candidates:
            return None
        return max(self.candidates, key=lambda item: item.confidence)


class ScanResult(BaseModel):
    """Complete scan result, including metadata and inferred candidates."""

    model_config = ConfigDict(use_enum_values=True)

    request: ScanRequest
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    samples: list[ScanSample] = Field(default_factory=list)
    observations: list[RegisterObservation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def sample_count(self) -> int:
        return len(self.samples)

    def to_plain_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")
