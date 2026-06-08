"""Export scan results to machine-readable files and human reports."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from jinja2 import Template

from .models import InferenceCandidate, RegisterObservation, ScanResult


def write_result(result: ScanResult, output: Path) -> None:
    """Write a scan result based on file extension."""

    suffix = output.suffix.lower()
    output.parent.mkdir(parents=True, exist_ok=True)
    if suffix == ".json":
        output.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    elif suffix == ".csv":
        write_csv(result, output)
    elif suffix in {".md", ".markdown"}:
        output.write_text(render_markdown(result), encoding="utf-8")
    elif suffix in {".html", ".htm"}:
        output.write_text(render_html(result), encoding="utf-8")
    else:
        raise ValueError("Output path must end in .json, .csv, .md, or .html")


def write_csv(result: ScanResult, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "address",
                "values",
                "best_type",
                "confidence",
                "width",
                "byte_order",
                "preview",
                "bit_flags",
                "evidence",
            ],
        )
        writer.writeheader()
        for observation in result.observations:
            best = observation.best_candidate
            writer.writerow(_csv_row(observation, best))


def render_markdown(result: ScanResult) -> str:
    rows = []
    for observation in result.observations:
        best = observation.best_candidate
        rows.append(
            {
                "address": observation.address,
                "v": _join_values(observation.values),
                "best": best.type_label if best else "",
                "conf": f"{best.confidence:.2f}" if best else "",
                "p": best.value_preview if best else "",
                "bits": ", ".join(str(bit) for bit in observation.bit_flags),
            }
        )

    errors = "\n".join(f"- {error}" for error in result.errors) or "- None"
    warnings = "\n".join(f"- {warning}" for warning in result.warnings) or "- None"

    template = Template(
        """# Modbus Register Explorer Report

Generated: {{ generated_at }}

## Scan

- Endpoint: `{{ request.host }}:{{ request.port }}`
- Unit ID: `{{ request.unit_id }}`
- Area: `{{ request.area }}`
- Address range: `{{ request.start }}..{{ request.start + request.count - 1 }}`
- Samples: `{{ request.samples }}`
- Batch size: `{{ request.batch_size }}`

## Status

Warnings:
{{ warnings }}

Errors:
{{ errors }}

## Safety

- Mode: read-only Modbus TCP register reads.
- No write operations are implemented or performed.
- Use only on authorized networks and devices.

## Inferred Registers

| Address | Values | Best candidate | Confidence | Preview | Active bits |
|---:|---|---|---:|---|---|
{% for row in rows -%}
| {{ row.address }} | {{ row.v }} | {{ row.best }} | {{ row.conf }} | {{ row.p }} | {{ row.bits }} |
{% endfor %}

> Inference results are candidates for engineering review, not proof of device semantics.
"""
    )
    return template.render(
        generated_at=result.generated_at.isoformat(),
        request=result.request,
        rows=rows,
        warnings=warnings,
        errors=errors,
    )


def render_html(result: ScanResult) -> str:
    rows = [
        {
            "address": observation.address,
            "v": _join_values(observation.values),
            "best": observation.best_candidate.type_label if observation.best_candidate else "",
            "conf": f"{observation.best_candidate.confidence:.2f}" if observation.best_candidate else "",
            "p": observation.best_candidate.value_preview if observation.best_candidate else "",
            "bits": ", ".join(str(bit) for bit in observation.bit_flags),
            "candidates": observation.candidates[:5],
        }
        for observation in result.observations
    ]
    template = Template(
        """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Modbus Register Explorer Report</title>
  <style>
    :root { color-scheme: light dark; }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 2rem; line-height: 1.5; }
    header { border-bottom: 1px solid #8884; margin-bottom: 1.5rem; padding-bottom: 1rem; }
    table { border-collapse: collapse; width: 100%; font-size: 0.92rem; }
    th, td { border: 1px solid #8884; padding: 0.45rem 0.55rem; vertical-align: top; }
    th { text-align: left; background: #8882; }
    .status { display: flex; gap: 1rem; flex-wrap: wrap; }
    .panel { border: 1px solid #8884; border-radius: 6px; padding: 0.75rem 1rem; min-width: 18rem; }
    code { background: #8882; padding: 0.1rem 0.25rem; border-radius: 4px; }
    .muted { opacity: 0.75; }
  </style>
</head>
<body>
  <header>
    <h1>Modbus Register Explorer Report</h1>
    <p class="muted">Generated {{ generated_at }}</p>
    <p><code>{{ request.host }}:{{ request.port }}</code>,
      unit <code>{{ request.unit_id }}</code>,
      area <code>{{ request.area }}</code>,
      range <code>{{ request.start }}..{{ request.start + request.count - 1 }}</code></p>
  </header>
  <section class="status">
    <div class="panel"><strong>Warnings</strong><br>
      {% if warnings %}
      <ul>{% for item in warnings %}<li>{{ item }}</li>{% endfor %}</ul>
      {% else %}<span>None</span>{% endif %}
    </div>
    <div class="panel"><strong>Errors</strong><br>
      {% if errors %}
      <ul>{% for item in errors %}<li>{{ item }}</li>{% endfor %}</ul>
      {% else %}<span>None</span>{% endif %}
    </div>
  </section>
  <section class="panel">
    <strong>Safety</strong>
    <ul>
      <li>Mode: read-only Modbus TCP register reads.</li>
      <li>No write operations are implemented or performed.</li>
      <li>Use only on authorized networks and devices.</li>
    </ul>
  </section>
  <h2>Inferred Registers</h2>
  <table>
    <thead>
      <tr>
        <th>Address</th><th>Values</th><th>Best candidate</th>
        <th>Confidence</th><th>Preview</th><th>Active bits</th>
      </tr>
    </thead>
    <tbody>
      {% for row in rows %}
      <tr>
        <td>{{ row.address }}</td><td>{{ row.v }}</td><td>{{ row.best }}</td>
        <td>{{ row.conf }}</td><td>{{ row.p }}</td><td>{{ row.bits }}</td>
      </tr>
      {% endfor %}
    </tbody>
  </table>
  <p class="muted">Inference results are candidates for engineering review, not proof of device semantics.</p>
</body>
</html>
"""
    )
    return template.render(
        generated_at=result.generated_at.isoformat(),
        request=result.request,
        rows=rows,
        warnings=result.warnings,
        errors=result.errors,
    )


def result_to_json(result: ScanResult) -> str:
    return json.dumps(result.to_plain_dict(), indent=2)


def _csv_row(observation: RegisterObservation, best: InferenceCandidate | None) -> dict[str, str | int | float]:
    return {
        "address": observation.address,
        "values": _join_values(observation.values),
        "best_type": best.type_name if best else "",
        "confidence": best.confidence if best else "",
        "width": best.width if best else "",
        "byte_order": best.byte_order if best and best.byte_order else "",
        "preview": best.value_preview if best else "",
        "bit_flags": " ".join(str(bit) for bit in observation.bit_flags),
        "evidence": " | ".join(best.evidence) if best else "",
    }


def _join_values(values: list[int]) -> str:
    return " ".join(str(value) for value in values)
