from __future__ import annotations

import pytest
from pydantic import ValidationError

from modbus_explorer.models import ScanRequest
from modbus_explorer.safety import assert_readonly_client, readonly_notice


def test_scan_request_rejects_invalid_address_span() -> None:
    with pytest.raises(ValidationError):
        ScanRequest(host="127.0.0.1", start=65535, count=2)


def test_readonly_notice_is_explicit() -> None:
    notice = readonly_notice().lower()

    assert "only reads" in notice
    assert "authorization" in notice


def test_readonly_client_guard_rejects_write_methods() -> None:
    class UnsafeClient:
        def write_register(self) -> None:
            pass

    with pytest.raises(RuntimeError, match="write_register"):
        assert_readonly_client(UnsafeClient())
