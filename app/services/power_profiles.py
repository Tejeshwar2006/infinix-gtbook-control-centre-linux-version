"""power-profiles-daemon / brightnessctl / supergfxctl integration.

Each function checks capability first and returns ``None``/a clear status
string rather than raising when the underlying tool isn't installed.
"""
from __future__ import annotations

import logging
import subprocess

from app.hardware.capabilities import detect

log = logging.getLogger("gtctl.power")


def _run(cmd: list[str], timeout: float = 2.0) -> str | None:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if out.returncode == 0:
            return out.stdout.strip()
        log.debug("%s exited %s: %s", cmd, out.returncode, out.stderr.strip())
    except (OSError, subprocess.TimeoutExpired) as exc:
        log.debug("command failed %s: %s", cmd, exc)
    return None


def list_power_profiles() -> list[str]:
    if not detect().power_profiles_daemon:
        return []
    out = _run(["powerprofilesctl", "list"])
    if not out:
        return []
    profiles = []
    for line in out.splitlines():
        line = line.strip()
        if line.startswith(("*", "-")) and ":" in line:
            name = line.lstrip("*- ").split(":", 1)[0].strip()
            profiles.append(name)
    return profiles


def get_power_profile() -> str | None:
    if not detect().power_profiles_daemon:
        return None
    return _run(["powerprofilesctl", "get"])


def set_power_profile(name: str) -> bool:
    if not detect().power_profiles_daemon:
        return False
    return _run(["powerprofilesctl", "set", name]) is not None


def get_brightness_percent() -> int | None:
    if not detect().brightnessctl:
        return None
    out = _run(["brightnessctl", "g"])
    max_out = _run(["brightnessctl", "m"])
    if out is None or max_out is None:
        return None
    try:
        return round(int(out) / int(max_out) * 100)
    except (ValueError, ZeroDivisionError):
        return None


def set_brightness_percent(pct: int) -> bool:
    if not detect().brightnessctl:
        return False
    pct = max(1, min(100, pct))
    return _run(["brightnessctl", "s", f"{pct}%"]) is not None


def get_gfx_mode() -> str | None:
    if not detect().supergfxctl:
        return None
    return _run(["supergfxctl", "-g"])


def list_gfx_modes() -> list[str]:
    if not detect().supergfxctl:
        return []
    out = _run(["supergfxctl", "-s"])
    return [m.strip() for m in out.split()] if out else []


def set_gfx_mode(mode: str) -> bool:
    if not detect().supergfxctl:
        return False
    return _run(["supergfxctl", "-m", mode]) is not None
