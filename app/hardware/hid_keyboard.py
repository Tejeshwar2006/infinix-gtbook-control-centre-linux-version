"""BYD N16 HID vendor interface over /dev/hidraw*, used only for the
diagnostic probe command (the actual RGB packets go over the USB bulk
endpoint in usb_rgb.py)."""
from __future__ import annotations

import array
import fcntl
import os

from app.hardware.capabilities import HIDRAW_VENDOR, with_hw_lock

# HIDIOCGFEATURE ioctl code for this device's report size, as empirically
# determined against the BYD N16 vendor interface. Left as a literal
# rather than re-derived from _IOC_* macros to avoid silently changing
# behavior that was verified against real hardware.
HIDIOCGFEATURE_N16 = 0xC0094806


class BYDKeyboard:
    REPORT_ID = 6
    REPORT_SIZE = 63

    def __init__(self, path: str = HIDRAW_VENDOR):
        self.path = path
        self.fd: int | None = None

    def open(self) -> "BYDKeyboard":
        self.fd = os.open(self.path, os.O_RDWR)
        return self

    def close(self) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def __enter__(self) -> "BYDKeyboard":
        return self.open()

    def __exit__(self, *exc) -> None:
        self.close()

    def send(self, data: bytes | list[int]) -> None:
        if isinstance(data, list):
            data = bytes(data)
        if self.fd is None:
            raise RuntimeError("device not open")
        os.write(self.fd, bytes([self.REPORT_ID]) + data)

    def recv(self) -> bytes:
        if self.fd is None:
            raise RuntimeError("device not open")
        data = os.read(self.fd, self.REPORT_SIZE + 1)
        if data and data[0] == self.REPORT_ID:
            return data[1:]
        return data

    @with_hw_lock
    def probe(self) -> list[int] | None:
        """Best-effort feature-report probe. Returns None on any failure
        instead of raising, since this is purely diagnostic."""
        try:
            self.open()
            buf = array.array("B", [self.REPORT_ID] + [0] * self.REPORT_SIZE)
            ret = fcntl.ioctl(self.fd, HIDIOCGFEATURE_N16, buf)
            return list(buf) if ret >= 0 else None
        except OSError:
            return None
        finally:
            self.close()
