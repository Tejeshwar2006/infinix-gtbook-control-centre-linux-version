"""Horizontal gauge bar with cyberpunk-style threshold coloring.

Unlike Textual's built-in ProgressBar (which is great for determinate
tasks), this is tuned for *live telemetry*: it recolors itself as the
value crosses warning/critical thresholds and can show an arbitrary
unit suffix (``%``, ``C``, ``rpm``, ...).
"""
from __future__ import annotations

from rich.text import Text
from textual.reactive import reactive
from textual.widget import Widget

_FILL = "█"
_EMPTY = "░"


class Gauge(Widget):
    DEFAULT_CSS = """
    Gauge {
        height: 1;
        width: 1fr;
    }
    """

    percent: reactive[float] = reactive(0.0, layout=False)
    label: reactive[str] = reactive("", layout=False)
    suffix: reactive[str] = reactive("%", layout=False)
    warn_at: reactive[float] = reactive(70.0, layout=False)
    crit_at: reactive[float] = reactive(90.0, layout=False)

    def __init__(
        self,
        label: str = "",
        *,
        suffix: str = "%",
        warn_at: float = 70.0,
        crit_at: float = 90.0,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.label = label
        self.suffix = suffix
        self.warn_at = warn_at
        self.crit_at = crit_at

    def watch_percent(self, value: float) -> None:
        self.refresh()

    def _color(self) -> str:
        if self.percent >= self.crit_at:
            return "#ff2d75"  # magenta-red, danger
        if self.percent >= self.warn_at:
            return "#ffb347"  # amber
        return "#00f0ff"  # neon cyan, nominal

    def render(self) -> Text:
        width = max(4, self.size.width - len(self.label) - 8)
        pct = max(0.0, min(100.0, self.percent))
        filled = round(width * pct / 100)
        bar = _FILL * filled + _EMPTY * (width - filled)
        color = self._color()
        text = Text()
        if self.label:
            text.append(f"{self.label:<4} ", style="bold #b893ff")
        text.append(bar, style=color)
        text.append(f" {pct:5.1f}{self.suffix}", style=f"bold {color}")
        return text
