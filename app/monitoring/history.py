"""Fixed-size history buffers backing the dashboard's sparkline graphs."""
from __future__ import annotations

from collections import deque


class RingBuffer:
    """Fixed-capacity float history with convenience stats."""

    def __init__(self, capacity: int = 60, fill: float = 0.0):
        self.capacity = capacity
        self._data: deque[float] = deque([fill] * capacity, maxlen=capacity)

    def push(self, value: float) -> None:
        self._data.append(float(value))

    def values(self) -> list[float]:
        return list(self._data)

    @property
    def latest(self) -> float:
        return self._data[-1] if self._data else 0.0

    @property
    def max(self) -> float:
        return max(self._data) if self._data else 0.0

    @property
    def avg(self) -> float:
        return sum(self._data) / len(self._data) if self._data else 0.0


class TelemetryHistory:
    """Named collection of ring buffers, one per metric, created lazily."""

    def __init__(self, capacity: int = 60):
        self.capacity = capacity
        self._buffers: dict[str, RingBuffer] = {}

    def push(self, name: str, value: float) -> None:
        if name not in self._buffers:
            self._buffers[name] = RingBuffer(self.capacity, fill=value)
        self._buffers[name].push(value)

    def get(self, name: str) -> RingBuffer:
        if name not in self._buffers:
            self._buffers[name] = RingBuffer(self.capacity)
        return self._buffers[name]
