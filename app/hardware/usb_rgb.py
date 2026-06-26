"""USB HID (BYD vendor interface) packet builders and transport for fan
mode notifications and keyboard RGB."""
from __future__ import annotations

import time

from app.hardware.capabilities import USB_PID, USB_VID, HardwareError, with_hw_lock
from app.hardware.wmba import FAN_USB_PARAMS

USB_IFACE = 1
USB_EP_OUT = 0x02

KEYBOARD_EFFECTS = {
    "static": 0x11,
    "breathing": 0x12,
    "wave": 0x13,
    "spectrum": 0x14,
    "marquee": 0x15,
    "neon": 0x16,
    "raindrop": 0x17,
    "reactive": 0x18,
}


def byd_cmd_byte(command: int, params: int) -> int:
    return ((command & 0x0F) << 4) | (params & 0x0F)


def build_fan_packet(mode: str) -> bytes:
    if mode not in FAN_USB_PARAMS:
        raise HardwareError(f"unknown fan usb mode: {mode!r}")
    packet = bytearray(64)
    packet[0] = 0x06
    packet[1] = byd_cmd_byte(4, FAN_USB_PARAMS[mode])
    packet[63] = sum(packet[1:63]) & 0xFF
    return bytes(packet)


def build_keyboard_packet(r: int, g: int, b: int, brightness: int, effect: str = "static") -> bytes:
    effect_byte = KEYBOARD_EFFECTS.get(effect, 0x11)
    payload = bytes(
        [0x00, effect_byte, 0x00, 0x00, 0x00, 0x00, 0x00, r & 0xFF, g & 0xFF, b & 0xFF, brightness & 0xFF]
    )
    return payload + bytes([sum(payload) & 0xFF])


def usb_device():
    try:
        import usb.core
        import usb.util
    except ImportError as exc:
        raise HardwareError(f"pyusb not installed: {exc}") from exc
    dev = usb.core.find(idVendor=USB_VID, idProduct=USB_PID)
    if dev is None:
        raise HardwareError(f"USB device not found: {USB_VID:04x}:{USB_PID:04x}")
    try:
        dev.set_configuration()
    except usb.core.USBError as exc:
        if getattr(exc, "errno", None) != 16:  # 16 = already configured
            raise HardwareError(f"USB configuration failed: {exc}") from exc
    return dev, usb.util


@with_hw_lock
def write_usb(packet: bytes, timeout: int = 3000) -> int:
    dev, usb_util = usb_device()
    detached = False
    try:
        if dev.is_kernel_driver_active(USB_IFACE):
            dev.detach_kernel_driver(USB_IFACE)
            detached = True
    except Exception:  # noqa: BLE001 - not all platforms support this query
        pass
    try:
        usb_util.claim_interface(dev, USB_IFACE)
        written = dev.write(USB_EP_OUT, packet, timeout=timeout)
        time.sleep(0.05)
        return int(written)
    except Exception as exc:  # noqa: BLE001
        raise HardwareError(f"USB write failed: {exc}") from exc
    finally:
        try:
            usb_util.release_interface(dev, USB_IFACE)
        except Exception:  # noqa: BLE001
            pass
        if detached:
            try:
                dev.attach_kernel_driver(USB_IFACE)
            except Exception:  # noqa: BLE001
                pass


def send_usb_fan(mode: str) -> int:
    return write_usb(build_fan_packet(mode))


def send_keyboard(r: int, g: int, b: int, brightness: int, effect: str = "static") -> int:
    return write_usb(build_keyboard_packet(r, g, b, brightness, effect))
