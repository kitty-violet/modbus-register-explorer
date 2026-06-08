from __future__ import annotations

import json

from modbus_explorer.infer import infer_observations
from modbus_explorer.models import ScanRequest, ScanResult
from modbus_explorer.report import render_html, render_markdown, write_result


def sample_result() -> ScanResult:
    return ScanResult(
        request=ScanRequest(host="192.0.2.10", start=0, count=2),
        observations=infer_observations([{0: 123, 1: 456}]),
    )


def test_markdown_report_contains_scan_metadata() -> None:
    report = render_markdown(sample_result())

    assert "Modbus Register Explorer Report" in report
    assert "192.0.2.10:502" in report
    assert "| 0 |" in report
    assert "built-in method" not in report


def test_html_report_contains_register_table() -> None:
    report = render_html(sample_result())

    assert "<table>" in report
    assert "Inferred Registers" in report
    assert "192.0.2.10" in report
    assert "built-in method" not in report


def test_write_json_and_csv(tmp_path) -> None:
    result = sample_result()
    json_path = tmp_path / "scan.json"
    csv_path = tmp_path / "scan.csv"

    write_result(result, json_path)
    write_result(result, csv_path)

    assert json.loads(json_path.read_text(encoding="utf-8"))["request"]["host"] == "192.0.2.10"
    assert "best_type" in csv_path.read_text(encoding="utf-8")
