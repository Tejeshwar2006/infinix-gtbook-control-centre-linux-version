"""Compact braille-block sparkline, used for CPU/GPU/fan history strips."""
from __future__ import annotations

from rich.text import Text
from textual.reactive import reactive
from textual.widget import Widget

_BLOCKS = " ▁▂▃▄▅▆▇█"


class Sparkline(Widget):
    """Renders a list of floats as a single-line block graph.

    Set ``.data`` to a list of values and (optionally) ``.value_range`` to
    a fixed ``(min, max)``; otherwise the range auto-scales to the data.
    """

    DEFAULT_CSS = """
    Sparkline {
        height: 1;
        width: 1fr;
        color: $accent;
    }
    """

    data: reactive[list[float]] = reactive(list, layout=False)
    value_range: reactive[tuple[float, float] | None] = reactive(None, layout=False)

    def __init__(self, *, color: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self._color = color

    def watch_data(self, value: list[float]) -> None:
        self.refresh()

    def render(self) -> Text:
        values = self.data or [0.0]
        if self.value_range:
            lo, hi = self.value_range
        else:
            lo, hi = min(values), max(values)
        span = (hi - lo) or 1.0
        chars = []
        for v in values:
            norm = max(0.0, min(1.0, (v - lo) / span))
            idx = round(norm * (len(_BLOCKS) - 1))
            chars.append(_BLOCKS[idx])
        style = self._color or "accent"
        return Text("".join(chars), style=style)
