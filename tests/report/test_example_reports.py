from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"


def test_sample_json_and_csv_describe_same_registers() -> None:
    sample = json.loads((EXAMPLES / "sample_scan.json").read_text(encoding="utf-8"))
    with (EXAMPLES / "sample_scan.csv").open(newline="", encoding="utf-8") as csv_file:
        rows = list(csv.DictReader(csv_file))

    json_addresses = [str(observation["address"]) for observation in sample["observations"]]
    csv_addresses = [row["address"] for row in rows]

    assert csv_addresses == json_addresses
    assert {row["best_type"] for row in rows} >= {
        "uint16",
        "int16",
        "float32",
        "bit_flags",
    }


def test_markdown_and_html_reports_keep_safety_notice_visible() -> None:
    markdown = (EXAMPLES / "sample_report.md").read_text(encoding="utf-8").lower()
    html = (EXAMPLES / "sample_report.html").read_text(encoding="utf-8").lower()

    for report in (markdown, html):
        assert "read-only" in report
        assert "no write operations" in report
        assert "authorized" in report
