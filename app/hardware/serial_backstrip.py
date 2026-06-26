"""Backstrip (chassis underglow) lighting control.

Two parts: an EC bit toggled through the WMBA bridge (enable/disable), and
a 17-byte packet sent over a UART exposed as a normal tty device,
auto-detected via its ACPI firmware-node UID.
"""
from __future__ import annotations

import glob
import os
from pathlib import Path

from app.hardware.capabilities import HardwareError, with_hw_lock
from app.hardware.wmba import find_wmba

EC_ADDR_LIGHT = 0x5E
BIT_KEYBOARD = 0x01
BIT_BACKSTRIP = 0x02
BIT_LIGHT_PAGE = 0x80

BACKLIGHT_COMMAND = {
    "off": 0, "always": 1, "breath": 2, "rythm": 3, "rhythm": 3,
    "jump": 4, "round": 5, "cover": 6, "slice": 7, "balance": 8, "game": 9,
}
BACKSTRIP_MODES = ["always", "breath", "rythm", "jump", "round", "cover", "slice", "balance", "game"]


def parse_audio_bytes(spec: str) -> tuple[int, int, int, int]:
    parts = [p.strip() for p in spec.split(",") if p.strip()]
    if len(parts) != 4:
        raise ValueError("audio must be 4 comma-separated bytes")
    return tuple(int(p, 0) & 0xFF for p in parts)  # type: ignore[return-value]


def build_backstrip_packet(command, r, g, b, speed, level_raw, audio4) -> bytes:
    packet = bytearray(17)
    packet[0] = 0x34
    packet[1] = 0x0E
    packet[2] = command & 0xFF
    packet[3] = r & 0xFF
    packet[5] = g & 0xFF
    packet[7] = b & 0xFF
    packet[9] = speed & 0xFF
    packet[10] = level_raw & 0xFF
    if command in (3, 4, 5, 6):
        packet[12], packet[13], packet[14], packet[15] = audio4
    return bytes(packet)


def detect_serialiouart1_tty() -> str | None:
    for tty_path in sorted(glob.glob("/sys/class/tty/ttyS*")):
        uid_path = os.path.join(tty_path, "device", "firmware_node", "uid")
        try:
            uid = Path(uid_path).read_text(encoding="ascii", errors="ignore").strip()
        except OSError:
            continue
        if uid.lower() == "serialiouart1":
            return "/dev/" + os.path.basename(tty_path)
    return None


@with_hw_lock
def write_serial_packet(tty_dev: str, packet: bytes) -> None:
    import termios

    try:
        fd = os.open(tty_dev, os.O_RDWR | os.O_NOCTTY | os.O_SYNC)
    except OSError as exc:
        raise HardwareError(f"could not open {tty_dev}: {exc}") from exc
    try:
        attrs = termios.tcgetattr(fd)
        attrs[0] = 0
        attrs[1] = 0
        attrs[3] = 0
        attrs[2] &= ~(termios.PARENB | termios.CSTOPB | termios.CSIZE | getattr(termios, "CRTSCTS", 0))
        attrs[2] |= termios.CS8 | termios.CREAD | termios.CLOCAL
        attrs[4] = termios.B115200
        attrs[5] = termios.B115200
        attrs[6][termios.VMIN] = 0
        attrs[6][termios.VTIME] = 5
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        os.write(fd, packet)
        termios.tcdrain(fd)
    except OSError as exc:
        raise HardwareError(f"serial write failed: {exc}") from exc
    finally:
        os.close(fd)


def set_backstrip(
    on: bool,
    r: int,
    g: int,
    b: int,
    mode: str = "always",
    speed: int = 1,
    brightness_percent: int = 100,
    raw_level: int | None = None,
    audio: str = "0,1,2,3",
    tty_override: str | None = None,
) -> None:
    wmba = find_wmba()
    before = wmba.ec_read(EC_ADDR_LIGHT) & 0xFF
    light1 = before & BIT_KEYBOARD
    light_page = before & BIT_LIGHT_PAGE
    target = (light1 | light_page) if on else (BIT_BACKSTRIP | light1 | light_page)
    wmba.ec_write(EC_ADDR_LIGHT, target)

    tty_dev = tty_override or detect_serialiouart1_tty()
    if not tty_dev:
        raise HardwareError("could not auto-detect SerialIoUart1 tty; pass an explicit override")

    if raw_level is None:
        level = int(max(0, min(100, brightness_percent)) * 0.44) & 0xFF
    else:
        level = int(raw_level) & 0xFF

    command = BACKLIGHT_COMMAND["off"] if not on else BACKLIGHT_COMMAND.get(mode, 1)
    packet = build_backstrip_packet(command, r, g, b, int(speed) & 0xFF, level, parse_audio_bytes(audio))
    write_serial_packet(tty_dev, packet)
