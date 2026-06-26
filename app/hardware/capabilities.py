"""Capability detection and shared hardware primitives.

Every concrete backend (EC debugfs, WMBA/ACPI, USB HID, hidraw, serial
backstrip) is optional: a given kernel/BIOS/laptop revision may expose only
some of them. This module centralizes:

* ``HardwareError`` - the single exception type hardware code raises, so
  callers can catch one thing instead of guessing at IOError/RuntimeError/etc.
* ``HW_LOCK`` - a process-wide lock serializing all physical EC/USB/serial
  writes. The original TUI let multiple Textual workers hit the EC/USB
  device concurrently from different button presses; that's a real race
  (interleaved multi-byte EC writes, USB control transfers) that could send
  garbage to the embedded controller. Every hardware-touching call in this
  codebase acquires this lock first.
* ``Capabilities`` - a one-shot probe of what's actually available on this
  machine, cached for the process lifetime (re-probe via ``detect(force=True)``).
"""
from __future__ import annotations

import functools
import os
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, TypeVar

T = TypeVar("T")

HW_LOCK = threading.RLock()


class HardwareError(RuntimeError):
    """Raised for any expected hardware-access failure (missing device,
    permission denied, kernel module not loaded, etc.). Callers should
    show ``str(exc)`` to the user rather than a traceback."""


def with_hw_lock(fn: Callable[..., T]) -> Callable[..., T]:
    """Decorator serializing access to physical hardware across threads."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with HW_LOCK:
            return fn(*args, **kwargs)

    return wrapper


EC_IO = "/sys/kernel/debug/ec/ec0/io"
ACPI_CALL_PATH = "/proc/acpi/call"
HIDRAW_VENDOR = "/dev/hidraw1"
USB_VID = 0x340E
USB_PID = 0x8002


def _path_rw(path: str) -> bool:
    return os.path.exists(path) and os.access(path, os.R_OK | os.W_OK)


def _usb_present() -> bool:
    try:
        import usb.core  # noqa: F401
    except ImportError:
        return False
    try:
        return usb.core.find(idVendor=USB_VID, idProduct=USB_PID) is not None
    except Exception:
        return False


def _hidraw_present() -> bool:
    return os.path.exists(HIDRAW_VENDOR) and os.access(HIDRAW_VENDOR, os.R_OK | os.W_OK)


def _serial_backstrip_present() -> bool:
    import glob
    for tty_path in glob.glob("/sys/class/tty/ttyS*"):
        uid_path = os.path.join(tty_path, "device", "firmware_node", "uid")
        try:
            uid = Path(uid_path).read_text(errors="ignore").strip()
        except OSError:
            continue
        if uid.lower() == "serialiouart1":
            return True
    return False


def _binary_present(name: str) -> bool:
    return shutil.which(name) is not None


@dataclass
class Capabilities:
    """Snapshot of which hardware interfaces are usable right now."""

    ec_debugfs: bool = False
    acpi_call: bool = False
    usb_device: bool = False
    hidraw: bool = False
    serial_backstrip: bool = False
    lm_sensors: bool = False
    upower: bool = False
    power_profiles_daemon: bool = False
    brightnessctl: bool = False
    supergfxctl: bool = False
    nvidia_smi: bool = False

    # Anything true here means we have at least one real fan/mode/RGB path.
    @property
    def any_fan_control(self) -> bool:
        return self.acpi_call or self.usb_device

    @property
    def any_rgb_control(self) -> bool:
        return self.usb_device or self.hidraw or self.serial_backstrip

    @property
    def fully_simulated(self) -> bool:
        return not (self.ec_debugfs or self.acpi_call or self.usb_device or self.hidraw)


_cached_caps: Capabilities | None = None
_force_simulated = False


def force_simulated_mode(enabled: bool) -> None:
    """Force every capability to False, regardless of what's actually
    present, so the app runs fully on the mock backend. Used by
    ``--simulate`` and ``Settings.simulate_hardware``."""
    global _force_simulated, _cached_caps
    _force_simulated = enabled
    _cached_caps = None


def detect(force: bool = False) -> Capabilities:
    global _cached_caps
    if _force_simulated:
        return Capabilities()
    if _cached_caps is not None and not force:
        return _cached_caps

    caps = Capabilities(
        ec_debugfs=_path_rw(EC_IO),
        acpi_call=_path_rw(ACPI_CALL_PATH),
        usb_device=_usb_present(),
        hidraw=_hidraw_present(),
        serial_backstrip=_serial_backstrip_present(),
        lm_sensors=_binary_present("sensors"),
        upower=_binary_present("upower"),
        power_profiles_daemon=_binary_present("powerprofilesctl"),
        brightnessctl=_binary_present("brightnessctl"),
        supergfxctl=_binary_present("supergfxctl"),
        nvidia_smi=_binary_present("nvidia-smi"),
    )
    _cached_caps = caps
    return caps
