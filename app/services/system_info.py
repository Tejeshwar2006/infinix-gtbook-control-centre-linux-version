"""Static-ish system info: uptime, kernel, distro, desktop environment."""
from __future__ import annotations

import os
import platform
import time
from dataclasses import dataclass

import psutil


@dataclass
class SystemInfo:
    hostname: str
    kernel: str
    distro: str
    desktop_env: str
    uptime_secs: float


def _read_os_release() -> str:
    path = "/etc/os-release"
    if not os.path.exists(path):
        return platform.system()
    values = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if "=" in line:
                    k, _, v = line.strip().partition("=")
                    values[k] = v.strip('"')
    except OSError:
        return platform.system()
    return values.get("PRETTY_NAME") or values.get("NAME") or platform.system()


def detect_desktop_environment() -> str:
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "Hyprland"
    if os.environ.get("SWAYSOCK"):
        return "Sway"
    xdg = os.environ.get("XDG_CURRENT_DESKTOP", "")
    if xdg:
        return xdg
    session = os.environ.get("DESKTOP_SESSION", "")
    if session:
        return session
    return "Unknown"


def read_system_info() -> SystemInfo:
    uname = platform.uname()
    return SystemInfo(
        hostname=uname.node,
        kernel=uname.release,
        distro=_read_os_release(),
        desktop_env=detect_desktop_environment(),
        uptime_secs=time.time() - psutil.boot_time(),
    )


def format_uptime(secs: float) -> str:
    secs = int(secs)
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)
