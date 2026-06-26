"""A minimal, mouse- and keyboard-operable horizontal slider.

Textual doesn't ship a stable ``Slider`` widget, so this implements just
enough for RGB/brightness/speed controls: click-to-set, drag, arrow keys,
Home/End, emits ``Slider.Changed`` on every value update.
"""
from __future__ import annotations

from rich.text import Text
from textual import events
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget

_TRACK = "─"
_FILL = "━"
_HANDLE = "●"


class Slider(Widget):
    can_focus = True
    DEFAULT_CSS = """
    Slider {
        height: 1;
        width: 1fr;
    }
    Slider:focus {
        text-style: bold;
    }
    """

    value: reactive[int] = reactive(0, layout=False)

    class Changed(Message):
        def __init__(self, slider: "Slider", value: int) -> None:
            self.slider = slider
            self.value = value
            super().__init__()

    def __init__(
        self,
        min: int = 0,
        max: int = 255,
        value: int = 0,
        *,
        step: int = 1,
        color: str = "#00f0ff",
        id: str | None = None,
    ):
        super().__init__(id=id)
        self._min = min
        self._max = max
        self._step = step
        self._color = color
        self.value = max if value > max else (min if value < min else value)

    def watch_value(self, value: int) -> None:
        self.refresh()
        self.post_message(self.Changed(self, value))

    def set_value(self, value: int) -> None:
        """Programmatic update (e.g. syncing from a linked HSV/hex field).
        Still triggers ``Changed``; callers that need to avoid feedback
        loops should guard with their own "syncing" flag, the same way
        ``ColorPicker`` does."""
        self.value = max(self._min, min(self._max, value))

    def _ratio(self) -> float:
        span = (self._max - self._min) or 1
        return (self.value - self._min) / span

    def render(self) -> Text:
        width = max(4, self.size.width - 1)
        filled = round(width * self._ratio())
        filled = max(0, min(width, filled))
        text = Text()
        if filled:
            text.append(_FILL * filled, style=self._color)
        text.append(_HANDLE, style=f"bold {self._color}")
        if width - filled:
            text.append(_TRACK * (width - filled), style="#3a3a55")
        return text

    def on_click(self, event: events.Click) -> None:
        self._set_from_x(event.x)
        self.focus()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if event.button:  # dragging with a button held
            self._set_from_x(event.x)

    def _set_from_x(self, x: int) -> None:
        width = max(1, self.size.width - 1)
        ratio = max(0.0, min(1.0, x / width))
        self.value = round(self._min + ratio * (self._max - self._min))

    def on_key(self, event: events.Key) -> None:
        if event.key in ("left", "down"):
            self.value = max(self._min, self.value - self._step)
            event.stop()
        elif event.key in ("right", "up"):
            self.value = min(self._max, self.value + self._step)
            event.stop()
        elif event.key == "home":
            self.value = self._min
            event.stop()
        elif event.key == "end":
            self.value = self._max
            event.stop()
