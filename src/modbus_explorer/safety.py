"""Safety guardrails for a read-only industrial protocol tool."""

from __future__ import annotations

READ_ONLY_NOTICE = (
    "Modbus Register Explorer only reads holding/input registers. "
    "Use it only on networks and devices where you have explicit authorization."
)

FORBIDDEN_WRITE_FUNCTIONS = {
    "write_coil",
    "write_coils",
    "write_register",
    "write_registers",
    "mask_write_register",
}


def readonly_notice() -> str:
    return READ_ONLY_NOTICE


def assert_readonly_client(client: object) -> None:
    """Fail fast if a supplied client exposes tempting write helpers.

    The scanner never calls write methods. This check is mostly a guardrail for
    adapters and future contributors, making the project boundary explicit.
    """

    exposed = sorted(name for name in FORBIDDEN_WRITE_FUNCTIONS if hasattr(client, name))
    if exposed:
        raise RuntimeError(
            "Read-only boundary violation: client exposes write methods "
            f"{', '.join(exposed)}. Use a read-only adapter."
        )
