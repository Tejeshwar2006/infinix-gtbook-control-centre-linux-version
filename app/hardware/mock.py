"""A self-consistent simulated machine state.

Used by the facade whenever real hardware isn't available so every screen
in the TUI stays interactive (sliders move, modes "apply", fans "spin up")
instead of just showing error text. This is also what makes the app
testable in CI / on a dev laptop with no Infinix EC present.
"""
from __future__ import annotations

import math
import random
import threading
import time
from dataclasses import dataclass, field


@dataclass
class MockState:
    mode: int = 1
    fan_full: bool = False
    cpu_fan_pct: int = 35
    gpu_fan_pct: int = 30
    kbd_rgb: tuple[int, int, int] = (0, 200, 255)
    kbd_brightness: int = 255
    kbd_effect: str = "static"
    kbd_on: bool = True
    backstrip_rgb: tuple[int, int, int] = (180, 0, 255)
    backstrip_mode: str = "always"
    backstrip_on: bool = False
    _t0: float = field(default_factory=time.monotonic)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def _phase(self) -> float:
        return time.monotonic() - self._t0

    def cpu_temp(self) -> int:
        base = {0: 45, 1: 58, 2: 72}.get(self.mode, 58)
        wobble = 6 * math.sin(self._phase() / 7) + random.uniform(-1.5, 1.5)
        boost = 15 if self.fan_full else 0
        return max(30, min(95, int(base + wobble - boost * 0.3)))

    def gpu_temp(self) -> int:
        return int(max(28, min(90, self.cpu_temp() - 6 + random.uniform(-2, 2))))

    def pch_temp(self) -> int:
        return int(max(30, min(75, self.cpu_temp() - 12)))

    def fan_pwm(self) -> int:
        if self.fan_full:
            return 255
        return int((self.cpu_fan_pct / 100) * 255)


_state: MockState | None = None
_state_lock = threading.Lock()


def state() -> MockState:
    global _state
    with _state_lock:
        if _state is None:
            _state = MockState()
        return _state
