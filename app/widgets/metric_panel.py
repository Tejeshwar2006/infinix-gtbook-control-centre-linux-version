"""A self-contained dashboard tile: title border + gauge + sparkline +
free-form detail text. Used for CPU/GPU/Memory/Battery/Cooling tiles."""
from __future__ import annotations

from textual.containers import Vertical
from textual.widgets import Static

from app.widgets.gauge import Gauge
from app.widgets.sparkline import Sparkline


class MetricPanel(Vertical):
    """Usage: instantiate, mount, then call ``update_metric()`` each tick."""

    DEFAULT_CSS = """
    MetricPanel {
        border: round $accent;
        border-title-color: $accent;
        border-title-style: bold;
        padding: 0 1;
        height: auto;
        min-height: 5;
        background: $panel;
    }
    MetricPanel > .metric-detail {
        color: $text-muted;
        height: auto;
    }
    """

    def __init__(
        self,
        title: str,
        *,
        suffix: str = "%",
        warn_at: float = 70.0,
        crit_at: float = 90.0,
        show_sparkline: bool = True,
        classes: str | None = None,
    ):
        super().__init__(classes=classes)
        self.border_title = title
        self._suffix = suffix
        self._warn_at = warn_at
        self._crit_at = crit_at
        self._show_sparkline = show_sparkline

    def compose(self):
        yield Gauge(suffix=self._suffix, warn_at=self._warn_at, crit_at=self._crit_at, id="gauge")
        if self._show_sparkline:
            yield Sparkline(id="sparkline")
        yield Static("", classes="metric-detail", id="detail")

    def update_metric(self, percent: float, detail: str = "", history: list[float] | None = None) -> None:
        self.query_one("#gauge", Gauge).percent = percent
        self.query_one("#detail", Static).update(detail)
        if self._show_sparkline and history is not None:
            self.query_one("#sparkline", Sparkline).data = history
