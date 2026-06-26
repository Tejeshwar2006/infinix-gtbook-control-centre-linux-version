"""RGB/HSV color picker with live swatch and hex input."""
from __future__ import annotations

from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.widgets import Input, Label, Static

from app.hardware.color import hex_to_rgb, hsv_to_rgb, rgb_to_hex, rgb_to_hsv


class ColorPicker(Vertical):
    DEFAULT_CSS = """
    ColorPicker {
        height: auto;
    }
    ColorPicker .row {
        height: 3;
        margin: 0 0 1 0;
    }
    ColorPicker .lbl {
        width: 4;
        color: $text-muted;
    }
    ColorPicker .inp {
        width: 5;
        height: 1;
        margin: 0 1 0 0;
    }
    ColorPicker #cp-hex {
        width: 9;
        height: 1;
        margin: 0 2 0 0;
    }
    ColorPicker #cp-swatch {
        height: 3;
        width: 1fr;
        border: round $accent;
        margin: 0 0 1 0;
    }
    """

    class ColorChanged(Message):
        def __init__(self, r: int, g: int, b: int) -> None:
            self.r, self.g, self.b = r, g, b
            super().__init__()

    def __init__(self, r: int = 0, g: int = 200, b: int = 255, id: str | None = None):
        super().__init__(id=id)
        self._r, self._g, self._b = r, g, b
        self._updating = False

    def compose(self):
        yield Static("", id="cp-swatch")
        with Horizontal(classes="row"):
            yield Label("HEX", classes="lbl")
            yield Input(value=rgb_to_hex(self._r, self._g, self._b), id="cp-hex")
        self.r_inp = Input(value=str(self._r), type="integer", id="cp-r")
        self.g_inp = Input(value=str(self._g), type="integer", id="cp-g")
        self.b_inp = Input(value=str(self._b), type="integer", id="cp-b")
        with Horizontal(classes="row"):
            yield Label("R", classes="lbl")
            yield self.r_inp
            yield Label("G", classes="lbl")
            yield self.g_inp
            yield Label("B", classes="lbl")
            yield self.b_inp
        h, s, v = rgb_to_hsv(self._r, self._g, self._b)
        self.h_inp = Input(value=str(h), type="integer", id="cp-h")
        self.s_inp = Input(value=str(s), type="integer", id="cp-s")
        self.v_inp = Input(value=str(v), type="integer", id="cp-v")
        with Horizontal(classes="row"):
            yield Label("H", classes="lbl")
            yield self.h_inp
            yield Label("S", classes="lbl")
            yield self.s_inp
            yield Label("V", classes="lbl")
            yield self.v_inp

    def on_mount(self) -> None:
        self._update_swatch()

    @property
    def rgb(self) -> tuple[int, int, int]:
        return self._r, self._g, self._b

    def set_rgb(self, r: int, g: int, b: int) -> None:
        self._r, self._g, self._b = r, g, b
        self._updating = True
        self.r_inp.value = str(r)
        self.g_inp.value = str(g)
        self.b_inp.value = str(b)
        h, s, v = rgb_to_hsv(r, g, b)
        self.h_inp.value = str(h)
        self.s_inp.value = str(s)
        self.v_inp.value = str(v)
        self.query_one("#cp-hex", Input).value = rgb_to_hex(r, g, b)
        self._updating = False
        self._update_swatch()

    def _update_swatch(self) -> None:
        self.query_one("#cp-swatch", Static).styles.background = f"rgb({self._r},{self._g},{self._b})"

    def _clamp(self, val: str, lo: int, hi: int, default: int) -> int:
        try:
            return max(lo, min(hi, int(val)))
        except (ValueError, TypeError):
            return default

    def _hsv_vals(self) -> tuple[int, int, int]:
        return (
            self._clamp(self.h_inp.value, 0, 360, 0),
            self._clamp(self.s_inp.value, 0, 100, 0),
            self._clamp(self.v_inp.value, 0, 100, 100),
        )

    def _rgb_vals(self) -> tuple[int, int, int]:
        return (
            self._clamp(self.r_inp.value, 0, 255, self._r),
            self._clamp(self.g_inp.value, 0, 255, self._g),
            self._clamp(self.b_inp.value, 0, 255, self._b),
        )

    def _sync_hsv_to_rgb(self) -> None:
        h, s, v = self._hsv_vals()
        r, g, b = hsv_to_rgb(h, s, v)
        self._r, self._g, self._b = r, g, b
        self.r_inp.value = str(r)
        self.g_inp.value = str(g)
        self.b_inp.value = str(b)
        self.query_one("#cp-hex", Input).value = rgb_to_hex(r, g, b)

    def _sync_rgb_to_hsv(self) -> None:
        r, g, b = self._rgb_vals()
        self._r, self._g, self._b = r, g, b
        h, s, v = rgb_to_hsv(r, g, b)
        self.h_inp.value = str(h)
        self.s_inp.value = str(s)
        self.v_inp.value = str(v)
        self.query_one("#cp-hex", Input).value = rgb_to_hex(r, g, b)

    def on_input_changed(self, event: Input.Changed) -> None:
        if self._updating:
            return
        self._updating = True
        iid = event.input.id or ""
        if iid in ("cp-h", "cp-s", "cp-v"):
            self._sync_hsv_to_rgb()
        elif iid in ("cp-r", "cp-g", "cp-b"):
            self._sync_rgb_to_hsv()
        elif iid == "cp-hex":
            try:
                r, g, b = hex_to_rgb(event.value)
                self._r, self._g, self._b = r, g, b
                self.r_inp.value = str(r)
                self.g_inp.value = str(g)
                self.b_inp.value = str(b)
                h, s, v = rgb_to_hsv(r, g, b)
                self.h_inp.value = str(h)
                self.s_inp.value = str(s)
                self.v_inp.value = str(v)
            except ValueError:
                self._updating = False
                return
        self._update_swatch()
        self._updating = False
