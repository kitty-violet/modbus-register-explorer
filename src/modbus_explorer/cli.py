"""Typer command line interface for Modbus Register Explorer."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from . import __version__
from .client import PymodbusTcpClientAdapter
from .models import RegisterArea, ScanRequest, ScanResult
from .report import write_result
from .safety import readonly_notice
from .scanner import scan_registers

app = typer.Typer(
    name="modbus-explorer",
    help="Read-only Modbus TCP register scanner and type inference tool.",
    no_args_is_help=True,
)
console = Console()


def version_callback(value: bool) -> None:
    if value:
        console.print(f"modbus-register-explorer {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool | None,
        typer.Option("--version", callback=version_callback, is_eager=True, help="Show version and exit."),
    ] = None,
) -> None:
    """Explore authorized Modbus TCP devices without writing registers."""


@app.command()
def scan(
    host: Annotated[str, typer.Argument(help="Modbus TCP host or IP address.")],
    port: Annotated[int, typer.Option("--port", "-p", min=1, max=65535, help="Modbus TCP port.")] = 502,
    unit_id: Annotated[int, typer.Option("--unit-id", "-u", min=0, max=247, help="Modbus unit/slave id.")] = 1,
    area: Annotated[RegisterArea, typer.Option("--area", "-a", help="Register area to read.")] = RegisterArea.HOLDING,
    start: Annotated[int, typer.Option("--start", "-s", min=0, max=65535, help="Start register address.")] = 0,
    count: Annotated[int, typer.Option("--count", "-c", min=1, help="Number of registers to scan.")] = 20,
    samples: Annotated[int, typer.Option("--samples", min=1, help="Number of sampling passes.")] = 1,
    interval: Annotated[float, typer.Option("--interval", min=0.0, help="Seconds between samples.")] = 0.0,
    batch_size: Annotated[int, typer.Option("--batch-size", min=1, max=125, help="Registers per request.")] = 120,
    timeout: Annotated[float, typer.Option("--timeout", min=0.1, help="Socket timeout in seconds.")] = 3.0,
    retries: Annotated[int, typer.Option("--retries", min=0, help="Retries per failed batch.")] = 1,
    out: Annotated[
        Path | None,
        typer.Option("--out", "-o", help="Optional .json, .csv, .md, or .html export path."),
    ] = None,
    fail_on_error: Annotated[
        bool,
        typer.Option("--fail-on-error", help="Return a non-zero exit code when read errors occur."),
    ] = False,
) -> None:
    """Scan holding/input registers and show likely data type candidates."""

    request = ScanRequest(
        host=host,
        port=port,
        unit_id=unit_id,
        area=area,
        start=start,
        count=count,
        samples=samples,
        interval=interval,
        batch_size=batch_size,
        timeout=timeout,
        retries=retries,
    )

    console.print(f"[bold]Safety:[/] {readonly_notice()}")
    client = PymodbusTcpClientAdapter(host=host, port=port, timeout=timeout)
    result = scan_registers(client, request)
    _print_summary(result)

    if out:
        write_result(result, out)
        console.print(f"Exported report: [bold]{out}[/]")

    if fail_on_error and result.errors:
        raise typer.Exit(2)


def _print_summary(result: ScanResult) -> None:
    if result.errors:
        console.print("[bold red]Read errors occurred:[/]")
        for error in result.errors:
            console.print(f"  - {error}")
    if result.warnings:
        console.print("[bold yellow]Warnings:[/]")
        for warning in result.warnings:
            console.print(f"  - {warning}")

    table = Table(title="Register Inference Candidates")
    table.add_column("Address", justify="right")
    table.add_column("Values")
    table.add_column("Best candidate")
    table.add_column("Confidence", justify="right")
    table.add_column("Preview")
    table.add_column("Active bits")

    for observation in result.observations:
        best = observation.best_candidate
        table.add_row(
            str(observation.address),
            " ".join(str(value) for value in observation.values),
            best.type_label if best else "",
            f"{best.confidence:.2f}" if best else "",
            best.value_preview if best else "",
            ", ".join(str(bit) for bit in observation.bit_flags),
        )
    console.print(table)


if __name__ == "__main__":
    app()
