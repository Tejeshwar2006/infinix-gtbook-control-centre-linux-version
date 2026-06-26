"""Direct EC RAM access via ``ec_sys`` debugfs.

This is the read side used for live telemetry (temps, fan PWM, power
state). Writing through this path is technically possible but the WMBA
ACPI bridge (see ``wmba.py``) is the path the vendor firmware itself uses
for mode/fan changes, so we keep writes there and use debugfs purely for
fast, lock-light polling reads.
"""
from __future__ import annotations

from app.hardware.capabilities import EC_IO, HardwareError, with_hw_lock

EC_MAP = {
    0x56: ("CPUT", "CPU temperature (C)"),
    0x57: ("CP2T", "CPU package temp 2 (C)"),
    0x58: ("GPUT", "GPU temperature (C)"),
    0x5D: ("VOLT", "Voltage"),
    0x5E: ("PCHT", "PCH temperature (C)"),
    0x5F: ("TMMD", "Thermal mode"),
    0xA8: ("PSTA", "Power state"),
    0xA9: ("ECN0", "EC notification"),
    0xAA: ("SCPS", "System CPU perf state"),
    0xAB: ("PWMV", "Fan PWM value"),
    0xD0: ("BTPC", "Battery temp (16-bit)"),
    0xE1: ("ECE1", "EC event 1"),
    0xE5: ("ECE2", "EC event 2"),
    0xE9: ("DGPS", "DGPU power state"),
    0xEB: ("ACTP", "AC thermal policy"),
    0xEC: ("CORP", "Core P-state"),
}


def ensure_ec_debugfs() -> None:
    import os

    if not os.path.exists(EC_IO):
        raise HardwareError(
            "EC debugfs not available. Run: sudo modprobe ec_sys write_support=1"
        )
    if not os.access(EC_IO, os.R_OK):
        raise HardwareError(f"{EC_IO} not readable; check permissions/group membership")


@with_hw_lock
def ec_read(offset: int, length: int = 1) -> list[int]:
    try:
        with open(EC_IO, "rb") as f:
            f.seek(offset)
            return list(f.read(length))
    except OSError as exc:
        raise HardwareError(f"EC read failed at 0x{offset:02X}: {exc}") from exc


def ec_read_int(offset: int, length: int = 1) -> int:
    data = ec_read(offset, length)
    return int.from_bytes(bytes(data), "little")


def get_temps() -> tuple[int, int]:
    ensure_ec_debugfs()
    return ec_read_int(0x56), ec_read_int(0x58)


def get_status() -> dict[str, int]:
    ensure_ec_debugfs()
    status: dict[str, int] = {}
    for offset, (name, _desc) in EC_MAP.items():
        length = 2 if name == "BTPC" else 1
        status[name] = ec_read_int(offset, length)
    return status


def dump_raw(length: int = 256) -> bytes:
    ensure_ec_debugfs()
    with open(EC_IO, "rb") as f:
        return f.read(length)
