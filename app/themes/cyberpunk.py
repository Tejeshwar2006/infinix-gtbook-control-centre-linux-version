"""Cyberpunk gaming control center theme — btop/TUF inspired."""
from __future__ import annotations

from textual.theme import Theme

NEON_CYAN = "#00f0ff"
ELECTRIC_BLUE = "#3da5ff"
PURPLE = "#9d4dff"
MAGENTA = "#ff2dd4"
DARK_BG = "#0a0e16"
DARK_PANEL = "#11182b"
AMBER = "#ffb347"
DANGER = "#ff2d75"
SUCCESS = "#39ff8c"
WARM_WHITE = "#d6e4ff"


def build_dark_theme(accent: str = NEON_CYAN) -> Theme:
    return Theme(
        name="gtctl-dark",
        dark=True,
        primary=accent,
        secondary=ELECTRIC_BLUE,
        accent=PURPLE,
        warning=AMBER,
        error=DANGER,
        success=SUCCESS,
        foreground=WARM_WHITE,
        background=DARK_BG,
        surface="#0e1422",
        panel=DARK_PANEL,
        boost="#1a2540",
        variables={
            "mode-quiet": SUCCESS,
            "mode-balanced": NEON_CYAN,
            "mode-gaming": DANGER,
        },
    )


def build_light_theme(accent: str = ELECTRIC_BLUE) -> Theme:
    return Theme(
        name="gtctl-light",
        dark=False,
        primary=accent,
        secondary=PURPLE,
        accent=MAGENTA,
        warning="#b06a00",
        error="#c4123f",
        success="#0a8f50",
        foreground="#10131c",
        background="#eef1f8",
        surface="#ffffff",
        panel="#dfe6f5",
        boost="#c9d4ec",
        variables={
            "mode-quiet": "#0a8f50",
            "mode-balanced": "#0066cc",
            "mode-gaming": "#c4123f",
        },
    )


GLOBAL_CSS = """
Screen {
    background: $background;
}

Header {
    background: $panel;
    color: $primary;
    text-style: bold;
}

Footer {
    background: $surface;
    color: $text-muted;
}

Horizontal { height: auto; }
Vertical { height: auto; }

.section-title {
    text-style: bold;
    color: $primary;
    height: 1;
}

.dim { color: $text-muted; }

Button {
    border: none;
    background: $panel;
    color: $foreground;
    min-width: 8;
    padding: 0 1;
    height: 1;
}

Button:hover {
    color: $primary;
    text-style: bold;
}

Button.-primary {
    border: tall $primary;
    color: $primary;
    text-style: bold;
}

Button.-danger {
    border: tall $error;
    color: $error;
    text-style: bold;
}

Button.-success {
    border: tall $success;
    color: $success;
    text-style: bold;
}

Button.-mode-quiet { color: $success; text-style: bold; }
Button.-mode-balanced { color: $primary; text-style: bold; }
Button.-mode-gaming { color: $error; text-style: bold; }

Input {
    border: round $boost;
    background: $surface;
}

Input:focus {
    border: round $primary;
}

DataTable {
    background: $surface;
}

DataTable > .datatable--header {
    background: $panel;
    color: $primary;
    text-style: bold;
}
"""

WIDGET_CSS = """
ColorPicker { height: auto; }
ColorPicker .picker-row { height: 1; margin: 0 0 1 0; }
ColorPicker .picker-label { width: 4; color: $text-muted; }
ColorPicker #swatch { height: 3; width: 1fr; border: round $accent; margin: 0 0 1 0; }
ColorPicker #hex-row { height: 3; margin: 0 0 1 0; }
ColorPicker #hex-input { width: 12; }

EffectBar { height: auto; width: 1fr; }
EffectBar Button { min-width: 10; margin: 0 1 0 0; }
EffectBar Button.-selected { background: $accent; color: $background; text-style: bold; }

Gauge { height: 1; width: 1fr; }
Sparkline { height: 1; width: 1fr; color: $accent; }

Slider { height: 1; width: 1fr; }
Slider:focus { text-style: bold; }

StatusBadge { width: auto; height: 1; padding: 0 1; text-style: bold; }
"""
