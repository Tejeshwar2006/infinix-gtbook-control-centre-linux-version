"""Small inline status badge, e.g. mode pill or the "SIM" simulated-data tag."""
from __future__ import annotations

from textual.reactive import reactive
from textual.widgets import Static

_VARIANT_COLORS = {
    "info": "#00f0ff",
    "ok": "#39ff8c",
    "warn": "#ffb347",
    "danger": "#ff2d75",
    "muted": "#7a7a90",
    "accent": "#bd93f9",
}


class StatusBadge(Static):
    DEFAULT_CSS = """
    StatusBadge {
        width: auto;
        height: 1;
        padding: 0 1;
        text-style: bold;
    }
    """

    variant: reactive[str] = reactive[str]("")

    def __init__(self, text: str = "", variant: str = "info", **kwargs):
        super().__init__(text, **kwargs)
        self.variant = variant

    def watch_variant(self, value: str) -> None:
        color = _VARIANT_COLORS.get(value, _VARIANT_COLORS["info"])
        self.styles.color = "black"
        self.styles.background = color

    def set_text(self, text: str, variant: str | None = None) -> None:
        self.update(text)
        if variant:
            self.variant = variant
