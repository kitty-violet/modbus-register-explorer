from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "modbus_explorer"
BANNED_WRITE_APIS = {
    "write_coil",
    "write_coils",
    "write_register",
    "write_registers",
    "mask_write_register",
    "readwrite_registers",
}


def _python_sources() -> list[Path]:
    if not SRC.exists():
        return []
    return sorted(SRC.glob("*.py"))


def test_source_does_not_call_modbus_write_apis() -> None:
    offenders: list[str] = []

    for source in _python_sources():
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr in BANNED_WRITE_APIS:
                offenders.append(f"{source.name}:{node.lineno}:{node.attr}")
            elif isinstance(node, ast.Name) and node.id in BANNED_WRITE_APIS:
                offenders.append(f"{source.name}:{node.lineno}:{node.id}")

    assert offenders == []


def test_readme_states_authorization_and_no_write_boundary() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()

    assert "read-only" in readme
    assert "authorization" in readme or "authorized" in readme
    assert "does not write" in readme or "no write operations" in readme


def test_cli_source_does_not_expose_write_commands_if_present() -> None:
    cli_source = SRC / "cli.py"
    if not cli_source.exists():
        return

    source = cli_source.read_text(encoding="utf-8").lower()

    assert "write-register" not in source
    assert "write-coil" not in source
    assert "scan" in source
