"""OS-level sensor readings, independent of the laptop-specific EC.

Everything here is best-effort: a missing tool/binary just means that
field comes back as ``None`` rather than raising.
"""
from __future__ import annotations

import json
import logging
import subprocess
from dataclasses import dataclass

import psutil

from app.hardware.capabilities import detect

log = logging.getLogger("gtctl.sensors")


@dataclass
class CpuInfo:
    percent: float
    per_core: list[float]
    freq_mhz: float | None
    temp_c: float | None


@dataclass
class MemInfo:
    ram_used_gb: float
    ram_total_gb: float
    ram_percent: float
    swap_used_gb: float
    swap_total_gb: float
    swap_percent: float


@dataclass
class BatteryInfo:
    percent: float | None
    charging: bool | None
    secs_remaining: int | None
    health_percent: float | None = None
    cycle_count: int | None = None


@dataclass
class GpuInfo:
    name: str | None
    usage_percent: float | None
    temp_c: float | None
    vram_used_mb: float | None
    vram_total_mb: float | None


def _run(cmd: list[str], timeout: float = 1.5) -> str | None:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if out.returncode == 0:
            return out.stdout
    except (OSError, subprocess.TimeoutExpired) as exc:
        log.debug("command failed %s: %s", cmd, exc)
    return None


def read_cpu() -> CpuInfo:
    percent = psutil.cpu_percent(interval=None)
    per_core = psutil.cpu_percent(interval=None, percpu=True)
    try:
        freq = psutil.cpu_freq()
        freq_mhz = freq.current if freq else None
    except Exception:  # noqa: BLE001 - not available on all platforms
        freq_mhz = None

    temp_c = _lm_sensors_temp(("coretemp", "k10temp", "cpu_thermal"))
    return CpuInfo(percent=percent, per_core=per_core, freq_mhz=freq_mhz, temp_c=temp_c)


def _lm_sensors_temp(chip_prefixes: tuple[str, ...]) -> float | None:
    if not detect().lm_sensors:
        return None
    out = _run(["sensors", "-j"])
    if not out:
        return None
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return None
    for chip, readings in data.items():
        if not any(chip.startswith(p) for p in chip_prefixes):
            continue
        for _label, values in readings.items():
            if not isinstance(values, dict):
                continue
            for key, val in values.items():
                if key.startswith("temp") and key.endswith("_input"):
                    return float(val)
    return None


def read_memory() -> MemInfo:
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    gb = 1024**3
    return MemInfo(
        ram_used_gb=vm.used / gb,
        ram_total_gb=vm.total / gb,
        ram_percent=vm.percent,
        swap_used_gb=sw.used / gb,
        swap_total_gb=sw.total / gb,
        swap_percent=sw.percent,
    )


def read_battery() -> BatteryInfo | None:
    batt = psutil.sensors_battery()
    if batt is None:
        return None
    secs = batt.secsleft if batt.secsleft not in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN) else None

    health, cycles = _upower_health()
    return BatteryInfo(
        percent=batt.percent,
        charging=batt.power_plugged,
        secs_remaining=secs,
        health_percent=health,
        cycle_count=cycles,
    )


def _upower_health() -> tuple[float | None, int | None]:
    if not detect().upower:
        return None, None
    devices = _run(["upower", "-e"])
    if not devices:
        return None, None
    bat_dev = next((line.strip() for line in devices.splitlines() if "battery" in line.lower()), None)
    if not bat_dev:
        return None, None
    info = _run(["upower", "-i", bat_dev])
    if not info:
        return None, None
    health = None
    cycles = None
    for line in info.splitlines():
        line = line.strip()
        if line.startswith("capacity:"):
            try:
                health = float(line.split(":", 1)[1].strip().rstrip("%"))
            except ValueError:
                pass
        elif line.startswith("charge-cycles:"):
            val = line.split(":", 1)[1].strip()
            if val.isdigit():
                cycles = int(val)
    return health, cycles


def read_gpu() -> GpuInfo | None:
    caps = detect()
    if caps.nvidia_smi:
        out = _run(
            [
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ]
        )
        if out:
            parts = [p.strip() for p in out.strip().splitlines()[0].split(",")]
            if len(parts) == 5:
                name, util, temp, used, total = parts
                try:
                    return GpuInfo(
                        name=name,
                        usage_percent=float(util),
                        temp_c=float(temp),
                        vram_used_mb=float(used),
                        vram_total_mb=float(total),
                    )
                except ValueError:
                    pass

    # AMD/integrated fallback: best-effort sysfs read, often unavailable.
    temp = _lm_sensors_temp(("amdgpu",))
    if temp is not None:
        return GpuInfo(name="GPU", usage_percent=None, temp_c=temp, vram_used_mb=None, vram_total_mb=None)
    return None
