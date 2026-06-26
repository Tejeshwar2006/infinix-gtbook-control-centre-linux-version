"""WMBA (AMW0) ACPI method bridge, used for EC writes the vendor tool
itself performs: performance mode, fan-full override, custom fan PWM.

Requires ``acpi_call`` kernel module and ``/proc/acpi/call`` writable.
"""
from __future__ import annotations

import os
import re
import struct
from dataclasses import dataclass

from app.hardware.capabilities import ACPI_CALL_PATH, HardwareError, with_hw_lock

WMBA_MAGIC = 0x4C445942
DEFAULT_WMBA_METHODS = (
    r"\_SB_.AMW0.WMBA",
    r"\_SB.AMW0.WMBA",
    r"\AMW0.WMBA",
)
WMBA_PORT = 0x300

EC_ADDR_SYSTEM_MODE = 0x40
EC_ADDR_FAN_FULL = 0x41
EC_ADDR_FAN_CPU_MAX = 0x06
EC_ADDR_FAN_GPU_MAX = 0x07
EC_ADDR_FAN_CPU = 0x08
EC_ADDR_FAN_GPU = 0x09
EC_ADDR_FAN_CPU_PWM = 0x4C
EC_ADDR_FAN_GPU_PWM = 0x4D

MODES = {
    "quiet": 0, "office": 0,
    "balanced": 1, "performance": 1,
    "gaming": 2, "game": 2,
}
MODE_NAMES = {0: "quiet/office", 1: "balanced/performance", 2: "gaming"}
FAN_USB_PARAMS = {
    "quiet": 0, "office": 0,
    "balanced": 1, "performance": 1,
    "gaming": 2, "game": 2,
    "full": 3, "off": 4,
}


def mode_label(value: int) -> str:
    return MODE_NAMES.get(value, f"unknown(0x{value:02x})")


def parse_acpi_int(reply: str) -> int:
    if not reply:
        raise HardwareError("empty ACPI reply")
    if "Error" in reply or "AE_" in reply:
        raise HardwareError(reply.strip())
    m = re.search(r"0x([0-9a-fA-F]+)", reply)
    if m:
        return int(m.group(1), 16)
    m = re.search(r"\b(\d+)\b", reply)
    if m:
        return int(m.group(1), 10)
    raise HardwareError(f"unparsed ACPI reply: {reply}")


def buf_literal(data: bytes) -> str:
    return ",".join(f"0x{b:02X}" for b in data)


def ensure_acpi_access() -> None:
    if not os.path.exists(ACPI_CALL_PATH):
        raise HardwareError("missing /proc/acpi/call; install/load the acpi_call kernel module")
    if not os.access(ACPI_CALL_PATH, os.R_OK | os.W_OK):
        raise HardwareError(
            "/proc/acpi/call not writable; run as root or: sudo chmod 666 /proc/acpi/call"
        )


@dataclass
class Wmba:
    method_path: str
    port: int

    @with_hw_lock
    def _call_raw(self, expr: str) -> str:
        try:
            with open(ACPI_CALL_PATH, "w", encoding="ascii") as f:
                f.write(expr)
            with open(ACPI_CALL_PATH, "r", encoding="ascii") as f:
                return f.read().strip()
        except OSError as exc:
            raise HardwareError(f"ACPI call failed: {exc}") from exc

    def call(self, method_id: int, payload: bytes) -> int:
        expr = f"{self.method_path} 0 {method_id} {{{buf_literal(payload)}}}"
        return parse_acpi_int(self._call_raw(expr))

    def probe(self) -> None:
        payload = struct.pack("<II", WMBA_MAGIC, 0x01) + (b"\x00" * 16)
        ret = self.call(1, payload)
        if ret < 0:
            raise HardwareError(f"WMBA probe failed: {ret}")

    def memio(self, rw: int, index: int, value: int = 0) -> int:
        payload = struct.pack(
            "<IQBBBBQ",
            WMBA_MAGIC,
            self.port & 0xFFFFFFFFFFFFFFFF,
            1,
            rw & 0xFF,
            8,
            index & 0xFF,
            value & 0xFFFFFFFFFFFFFFFF,
        )
        return self.call(2, payload)

    def io_write(self, index: int, value: int) -> None:
        self.memio(rw=1, index=index, value=value)

    def io_read(self, index: int) -> int:
        return self.memio(rw=0, index=index, value=0) & 0xFF

    def ec_read(self, addr: int) -> int:
        self.io_write(0x94, 0x00)
        self.io_write(0x92, 0x01)
        self.io_write(0x90, 0x00)
        self.io_write(0x91, addr & 0xFF)
        self.io_write(0x93, 0xA0)
        return self.io_read(0xA0)

    def ec_write(self, addr: int, value: int) -> None:
        self.io_write(0x94, 0x00)
        self.io_write(0x91, 0x00)
        self.io_write(0x92, 0x00)
        self.io_write(0x92, 0x01)
        self.io_write(0x90, 0x00)
        self.io_write(0x91, addr & 0xFF)
        self.io_write(0xA0, value & 0xFF)
        self.io_write(0x93, 0xA1)


_wmba_cache: Wmba | None = None


def find_wmba(path_arg: str | None = None, port: int = WMBA_PORT, force: bool = False) -> Wmba:
    global _wmba_cache
    if _wmba_cache is not None and not force and path_arg is None:
        return _wmba_cache

    ensure_acpi_access()
    candidates = (path_arg,) if path_arg else DEFAULT_WMBA_METHODS
    errors = []
    for path in candidates:
        wmba = Wmba(method_path=path, port=port)
        try:
            wmba.probe()
            if path_arg is None:
                _wmba_cache = wmba
            return wmba
        except Exception as exc:  # noqa: BLE001 - probing, want to try all candidates
            errors.append(f"{path}: {exc}")
    raise HardwareError(
        "no working WMBA method (tried: " + "; ".join(errors) + "); "
        "try: sudo chmod 666 /proc/acpi/call"
    )


@with_hw_lock
def wmi_query(bu01: int) -> int:
    ensure_acpi_access()
    payload = struct.pack("<II", WMBA_MAGIC, bu01) + (b"\x00" * 16)
    expr = f"{DEFAULT_WMBA_METHODS[0]} 0 1 {{{buf_literal(payload)}}}"
    with open(ACPI_CALL_PATH, "w", encoding="ascii") as f:
        f.write(expr)
    with open(ACPI_CALL_PATH, "r", encoding="ascii") as f:
        return parse_acpi_int(f.read().strip())


def full_fan_thresholds(system_mode: int) -> tuple[int, int]:
    if system_mode == 0:
        return 73, 96
    if system_mode == 1:
        return 104, 140
    return 144, 183


def read_fan_state() -> dict:
    """Best-effort snapshot of mode + fan registers for the dashboard."""
    wmba = find_wmba()
    return {
        "mode": wmba.ec_read(EC_ADDR_SYSTEM_MODE) & 0xFF,
        "fan_full": wmba.ec_read(EC_ADDR_FAN_FULL) & 0xFF,
        "cpu_fan": wmba.ec_read(EC_ADDR_FAN_CPU) & 0xFF,
        "gpu_fan": wmba.ec_read(EC_ADDR_FAN_GPU) & 0xFF,
        "cpu_fan_max": wmba.ec_read(EC_ADDR_FAN_CPU_MAX) & 0xFF,
        "gpu_fan_max": wmba.ec_read(EC_ADDR_FAN_GPU_MAX) & 0xFF,
    }


def set_system_mode(mode: str) -> tuple[int, int]:
    if mode not in MODES:
        raise HardwareError(f"unknown mode: {mode!r}")
    wmba = find_wmba()
    before = wmba.ec_read(EC_ADDR_SYSTEM_MODE) & 0xFF
    wmba.ec_write(EC_ADDR_SYSTEM_MODE, MODES[mode])
    after = wmba.ec_read(EC_ADDR_SYSTEM_MODE) & 0xFF
    return before, after


def set_full_fan(enabled: bool) -> tuple[int, int]:
    wmba = find_wmba()
    before = wmba.ec_read(EC_ADDR_FAN_FULL) & 0xFF
    if enabled:
        system_mode = wmba.ec_read(EC_ADDR_SYSTEM_MODE) & 0xFF
        cpu, gpu = full_fan_thresholds(system_mode)
        wmba.ec_write(EC_ADDR_FAN_FULL, 1)
        wmba.ec_write(EC_ADDR_FAN_CPU_PWM, cpu)
        wmba.ec_write(EC_ADDR_FAN_GPU_PWM, gpu)
    else:
        wmba.ec_write(EC_ADDR_FAN_FULL, 0)
    after = wmba.ec_read(EC_ADDR_FAN_FULL) & 0xFF
    return before, after


def set_custom_fan(cpu_pwm: int, gpu_pwm: int) -> None:
    wmba = find_wmba()
    wmba.ec_write(EC_ADDR_FAN_FULL, 1)
    wmba.ec_write(EC_ADDR_FAN_CPU_PWM, cpu_pwm & 0xFF)
    wmba.ec_write(EC_ADDR_FAN_GPU_PWM, gpu_pwm & 0xFF)
