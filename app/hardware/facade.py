"""Single entry point the UI/services layer talks to for anything
hardware-related.

Every function here returns plain data (dicts/tuples) and never raises:
on real-hardware failure it falls back to the simulated backend and tags
the result with ``simulated=True`` so the UI can show a small "SIM" badge
instead of crashing or dumping a traceback. This is what "must not crash
if a feature is unsupported" means in practice.
"""
from __future__ import annotations

import logging

from app.hardware import capabilities as caps_mod
from app.hardware import ec, mock, serial_backstrip, usb_rgb, wmba
from app.hardware.capabilities import HardwareError

log = logging.getLogger("gtctl.hardware")


def capabilities():
    return caps_mod.detect()


# --- Telemetry -------------------------------------------------------------

def read_telemetry() -> dict:
    """CPU/GPU temps + EC status registers, real or simulated."""
    caps = capabilities()
    if caps.ec_debugfs:
        try:
            status = ec.get_status()
            return {
                "simulated": False,
                "cpu_temp": status["CPUT"],
                "gpu_temp": status["GPUT"],
                "pch_temp": status["PCHT"],
                "pwm": status["PWMV"],
                "scps": status["SCPS"],
                "psta": status["PSTA"],
                "dgpu": status["DGPS"],
            }
        except HardwareError as exc:
            log.warning("EC telemetry read failed, falling back to simulation: %s", exc)

    st = mock.state()
    return {
        "simulated": True,
        "cpu_temp": st.cpu_temp(),
        "gpu_temp": st.gpu_temp(),
        "pch_temp": st.pch_temp(),
        "pwm": st.fan_pwm(),
        "scps": st.mode,
        "psta": 0,
        "dgpu": 1,
    }


def read_fan_state() -> dict:
    caps = capabilities()
    if caps.acpi_call:
        try:
            data = wmba.read_fan_state()
            data["simulated"] = False
            data["mode_label"] = wmba.mode_label(data["mode"])
            return data
        except HardwareError as exc:
            log.warning("WMBA fan read failed, falling back to simulation: %s", exc)

    st = mock.state()
    cpu_max, gpu_max = 255, 255
    return {
        "simulated": True,
        "mode": st.mode,
        "mode_label": wmba.mode_label(st.mode),
        "fan_full": int(st.fan_full),
        "cpu_fan": int(st.cpu_fan_pct / 100 * cpu_max),
        "gpu_fan": int(st.gpu_fan_pct / 100 * gpu_max),
        "cpu_fan_max": cpu_max,
        "gpu_fan_max": gpu_max,
    }


# --- Mode / fan control -----------------------------------------------------

def set_mode(mode: str) -> dict:
    caps = capabilities()
    if caps.acpi_call:
        try:
            before, after = wmba.set_system_mode(mode)
            try:
                if caps.usb_device:
                    usb_rgb.send_usb_fan(mode)
            except HardwareError as exc:
                log.debug("USB fan notify on mode change failed (non-fatal): %s", exc)
            return {"simulated": False, "before": before, "after": after}
        except HardwareError as exc:
            log.warning("set_mode via WMBA failed, simulating: %s", exc)

    st = mock.state()
    before = st.mode
    st.mode = wmba.MODES.get(mode, st.mode)
    return {"simulated": True, "before": before, "after": st.mode}


def set_full_fan(enabled: bool) -> dict:
    caps = capabilities()
    if caps.acpi_call:
        try:
            before, after = wmba.set_full_fan(enabled)
            try:
                if caps.usb_device:
                    usb_rgb.send_usb_fan("full" if enabled else "off")
            except HardwareError as exc:
                log.debug("USB fan notify failed (non-fatal): %s", exc)
            return {"simulated": False, "before": before, "after": after}
        except HardwareError as exc:
            log.warning("set_full_fan via WMBA failed, simulating: %s", exc)

    st = mock.state()
    before = int(st.fan_full)
    st.fan_full = enabled
    if enabled:
        st.cpu_fan_pct, st.gpu_fan_pct = 100, 100
    return {"simulated": True, "before": before, "after": int(enabled)}


def set_custom_fan(cpu_pct: int, gpu_pct: int) -> dict:
    cpu_pct = max(0, min(100, cpu_pct))
    gpu_pct = max(0, min(100, gpu_pct))
    caps = capabilities()
    if caps.acpi_call:
        try:
            wmba.set_custom_fan(int(cpu_pct * 2.55), int(gpu_pct * 2.55))
            return {"simulated": False, "cpu_pct": cpu_pct, "gpu_pct": gpu_pct}
        except HardwareError as exc:
            log.warning("set_custom_fan via WMBA failed, simulating: %s", exc)

    st = mock.state()
    st.fan_full = True
    st.cpu_fan_pct, st.gpu_fan_pct = cpu_pct, gpu_pct
    return {"simulated": True, "cpu_pct": cpu_pct, "gpu_pct": gpu_pct}


# --- RGB: keyboard -----------------------------------------------------------

def set_keyboard_rgb(r: int, g: int, b: int, brightness: int, effect: str = "static") -> dict:
    caps = capabilities()
    if caps.usb_device:
        try:
            usb_rgb.send_keyboard(r, g, b, brightness, effect)
            return {"simulated": False}
        except HardwareError as exc:
            log.warning("keyboard RGB write failed, simulating: %s", exc)

    st = mock.state()
    st.kbd_rgb = (r, g, b)
    st.kbd_brightness = brightness
    st.kbd_effect = effect
    st.kbd_on = brightness > 0
    return {"simulated": True}


# --- RGB: backstrip ----------------------------------------------------------

def set_backstrip_rgb(on: bool, r: int, g: int, b: int, mode: str, speed: int, brightness_pct: int) -> dict:
    caps = capabilities()
    if caps.acpi_call and caps.serial_backstrip:
        try:
            serial_backstrip.set_backstrip(on, r, g, b, mode, speed, brightness_pct)
            return {"simulated": False}
        except HardwareError as exc:
            log.warning("backstrip write failed, simulating: %s", exc)

    st = mock.state()
    st.backstrip_on = on
    st.backstrip_rgb = (r, g, b)
    st.backstrip_mode = mode
    return {"simulated": True}


# --- Diagnostics -------------------------------------------------------------

def hid_probe() -> dict:
    caps = capabilities()
    if not caps.hidraw:
        return {"available": False, "response": None}
    from app.hardware.hid_keyboard import BYDKeyboard

    kb = BYDKeyboard()
    result = kb.probe()
    return {"available": True, "response": bytes(result[:16]).hex() if result else None}


def ec_dump(length: int = 256) -> bytes | None:
    caps = capabilities()
    if not caps.ec_debugfs:
        return None
    try:
        return ec.dump_raw(length)
    except HardwareError:
        return None
