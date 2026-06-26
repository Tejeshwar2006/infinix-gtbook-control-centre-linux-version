#!/usr/bin/env python3
"""gtctl TUI — 2 screens: fans + combined RGB (keyboard + backstrip)."""
from __future__ import annotations

import os
import sys

os.environ["LANG"] = "en_US.UTF-8"
os.environ["LC_ALL"] = "en_US.UTF-8"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static
from textual import work

from app.hardware import facade
from app.hardware.color import hex_to_rgb, hsv_to_rgb, rgb_to_hex, rgb_to_hsv
from app.hardware.usb_rgb import KEYBOARD_EFFECTS
from app.hardware.serial_backstrip import BACKSTRIP_MODES
from app.widgets.slider import Slider
from app.widgets.status_badge import StatusBadge


COLOR_PRESETS = [
    ("Red", 255, 0, 0), ("Green", 0, 255, 0), ("Blue", 0, 0, 255),
    ("White", 255, 255, 255), ("Yellow", 255, 255, 0), ("Cyan", 0, 255, 255),
    ("Magenta", 255, 0, 255), ("Orange", 255, 165, 0), ("Purple", 128, 0, 255),
    ("Pink", 255, 192, 203), ("Teal", 0, 128, 128), ("Off", 0, 0, 0),
]


class FanGauge(Static):
    def __init__(self, label: str, id: str | None = None):
        super().__init__(id=id)
        self._label = label
        self._pct = 0.0

    def render(self) -> str:
        w = 30
        filled = round(self._pct / 100 * w)
        filled = max(0, min(w, filled))
        bar = "█" * filled + "░" * (w - filled)
        return f"[bold]{self._label:4s}[/] │{bar}│ {self._pct:5.1f}%"

    @property
    def percent(self) -> float:
        return self._pct

    @percent.setter
    def percent(self, value: float) -> None:
        self._pct = value
        self.refresh()


class FanScreen(Screen):
    CSS = """
    FanScreen { padding: 1 2; }
    FanScreen > .title { margin: 0 0 1 0; }
    FanScreen Horizontal { height: auto; padding: 1 0; border-bottom: solid $boost; }
    FanScreen Horizontal:last-of-type { border-bottom: none; }
    FanScreen .mode-btn { min-width: 12; margin: 0 0 0 0; }
    FanScreen Button { margin: 0 1 0 0; }
    FanScreen #fan-status { height: 1; color: $text-muted; }
    FanScreen .fl { width: 6; color: $text-muted; }
    FanScreen #custom-row { padding: 1 0; border-bottom: none; }
    """
    BINDINGS = [("escape", "dismiss_screen", "Back")]

    def compose(self):
        with Horizontal(classes="title"):
            yield Static("FANS & PERFORMANCE", classes="section-title")
            yield StatusBadge("LIVE", variant="ok", id="fan-sim-badge")
        with Horizontal():
            yield Button("QUIET", id="mode-quiet", classes="mode-btn")
            yield Button("BALANCED", id="mode-balanced", classes="mode-btn")
            yield Button("GAMING", id="mode-gaming", classes="mode-btn")
            yield Static("", id="fan-status")
        yield FanGauge("CPU", id="cpu-gauge")
        yield FanGauge("GPU", id="gpu-gauge")
        with Horizontal():
            yield Button("FULL SPEED", id="fan-full", classes="-danger")
            yield Button("AUTO", id="fan-auto", classes="-success")
        with Horizontal(id="custom-row"):
            yield Label("CPU%", classes="fl")
            yield Slider(0, 100, 100, color="#00f0ff", id="cpu-slider")
            yield Label("GPU%", classes="fl")
            yield Slider(0, 100, 100, color="#9d4dff", id="gpu-slider")
            yield Button("APPLY", id="apply-custom", classes="-primary")

    def on_mount(self):
        self._refresh()

    def action_dismiss_screen(self):
        self.dismiss()

    def _fan_refresh(self):
        try:
            fan = facade.read_fan_state()
            self.app.call_from_thread(self._apply_state, fan)
        except Exception:
            pass

    @work(thread=True)
    def _refresh(self):
        self._fan_refresh()

    def _apply_state(self, fan: dict):
        cpu_pct = (fan["cpu_fan"] / fan["cpu_fan_max"] * 100) if fan.get("cpu_fan_max") else 0
        gpu_pct = (fan["gpu_fan"] / fan["gpu_fan_max"] * 100) if fan.get("cpu_fan_max") else 0
        self.query_one("#cpu-gauge", FanGauge).percent = cpu_pct
        self.query_one("#gpu-gauge", FanGauge).percent = gpu_pct
        mode_label = fan.get("mode_label", "?")
        override = "FULL" if fan.get("fan_full") else "AUTO"
        self.query_one("#fan-status", Static).update(
            f"Mode: [bold $accent]{mode_label}[/]  |  Override: [bold]{override}[/]"
        )
        b = self.query_one("#fan-sim-badge", StatusBadge)
        b.set_text("SIM" if fan.get("simulated") else "LIVE", "warn" if fan.get("simulated") else "ok")

    def on_button_pressed(self, event: Button.Pressed):
        bid = event.button.id or ""
        if bid.startswith("mode-"):
            self._apply_mode(bid.removeprefix("mode-"))
        elif bid == "fan-full":
            self._apply_full(True)
        elif bid == "fan-auto":
            self._apply_full(False)
        elif bid == "apply-custom":
            cpu_pct = self.query_one("#cpu-slider", Slider).value
            gpu_pct = self.query_one("#gpu-slider", Slider).value
            self._apply_custom(cpu_pct, gpu_pct)

    @work(thread=True)
    def _apply_mode(self, mode: str):
        try:
            facade.set_mode(mode)
            self._fan_refresh()
        except Exception:
            pass

    @work(thread=True)
    def _apply_full(self, enabled: bool):
        try:
            facade.set_full_fan(enabled)
            self._fan_refresh()
        except Exception:
            pass

    @work(thread=True)
    def _apply_custom(self, cpu_pct: int, gpu_pct: int):
        try:
            facade.set_custom_fan(cpu_pct, gpu_pct)
            self._fan_refresh()
        except Exception:
            pass


class ColorInputs(Vertical):
    DEFAULT_CSS = """
    ColorInputs { height: auto; }
    ColorInputs .ci-row { height: 3; }
    ColorInputs .ci-lbl { width: 2; color: $text-muted; }
    ColorInputs .ci-inp { width: 4; height: 1; }
    ColorInputs .ci-hex { width: 8; height: 1; }
    ColorInputs #ci-btm { height: 3; }
    ColorInputs #ci-swatch { height: 3; width: 10; border: round $accent; margin: 0 0 0 1; }
    """

    def __init__(self, r: int = 0, g: int = 200, b: int = 255, brightness: int = 255):
        super().__init__()
        self._r, self._g, self._b = r, g, b
        self._br = brightness
        self._updating = False

    def compose(self):
        _, _, v = rgb_to_hsv(self._r, self._g, self._b)
        for ch, cid in [("R", "ci-r"), ("G", "ci-g"), ("B", "ci-b"), ("Br", "ci-br")]:
            val = str(getattr(self, f"_{ch.lower() if ch != 'Br' else 'br'}"))
            with Horizontal(classes="ci-row"):
                yield Label(ch, classes="ci-lbl")
                inp = Input(value=val, type="integer", id=cid)
                setattr(self, f"{cid[3:]}_inp", inp)
                yield inp
        with Horizontal(id="ci-btm"):
            yield Label("V", classes="ci-lbl")
            self.v_inp = Input(value=str(v), type="integer", id="ci-v")
            yield self.v_inp
            yield Label("HEX", classes="ci-lbl")
            self.hex_inp = Input(value=rgb_to_hex(self._r, self._g, self._b), id="ci-hex")
            yield self.hex_inp
            yield Static("", id="ci-swatch")

    def on_mount(self):
        self._update_swatch()

    @property
    def rgb(self) -> tuple[int, int, int]:
        return self._r, self._g, self._b

    @property
    def brightness(self) -> int:
        return self._br

    def set_rgb(self, r: int, g: int, b: int, brightness: int | None = None) -> None:
        self._updating = True
        self._r, self._g, self._b = r, g, b
        if brightness is not None:
            self._br = brightness
        self.r_inp.value = str(r)
        self.g_inp.value = str(g)
        self.b_inp.value = str(b)
        if brightness is not None:
            self.br_inp.value = str(brightness)
        _, _, v = rgb_to_hsv(r, g, b)
        self.v_inp.value = str(v)
        self.hex_inp.value = rgb_to_hex(r, g, b)
        self._updating = False
        self._update_swatch()

    def _update_swatch(self):
        self.query_one("#ci-swatch", Static).styles.background = f"rgb({self._r},{self._g},{self._b})"

    def _clamp(self, val: str, lo: int, hi: int, default: int) -> int:
        try:
            return max(lo, min(hi, int(val)))
        except (ValueError, TypeError):
            return default

    def _ci_vals(self):
        return (
            self._clamp(self.r_inp.value, 0, 255, self._r),
            self._clamp(self.g_inp.value, 0, 255, self._g),
            self._clamp(self.b_inp.value, 0, 255, self._b),
        )

    def _sync_rgb(self):
        r, g, b = self._ci_vals()
        self._r, self._g, self._b = r, g, b
        self._br = self._clamp(self.br_inp.value, 0, 255, self._br)
        _, _, v = rgb_to_hsv(r, g, b)
        self.v_inp.value = str(v)
        self.hex_inp.value = rgb_to_hex(r, g, b)

    def _sync_v(self):
        r, g, b = self._ci_vals()
        self._br = self._clamp(self.br_inp.value, 0, 255, self._br)
        h, _, _ = rgb_to_hsv(r, g, b)
        v = self._clamp(self.v_inp.value, 0, 100, 100)
        r, g, b = hsv_to_rgb(h, 100, v)
        self._r, self._g, self._b = r, g, b
        self.r_inp.value = str(r)
        self.g_inp.value = str(g)
        self.b_inp.value = str(b)
        self.hex_inp.value = rgb_to_hex(r, g, b)

    def on_input_changed(self, event: Input.Changed):
        if self._updating:
            return
        self._updating = True
        try:
            iid = event.input.id or ""
            if iid in ("ci-r", "ci-g", "ci-b", "ci-br"):
                self._sync_rgb()
            elif iid == "ci-v":
                self._sync_v()
            elif iid == "ci-hex":
                try:
                    r, g, b = hex_to_rgb(event.value)
                    self._r, self._g, self._b = r, g, b
                    self.r_inp.value = str(r)
                    self.g_inp.value = str(g)
                    self.b_inp.value = str(b)
                    _, _, v = rgb_to_hsv(r, g, b)
                    self.v_inp.value = str(v)
                except ValueError:
                    return
            self._update_swatch()
            if iid == "ci-br":
                try:
                    self.screen.query_one("#rgb-br-slider", Slider).value = self._br
                except Exception:
                    pass
        finally:
            self._updating = False


class RgbScreen(Screen):
    CSS = """
    RgbScreen { padding: 0 2; }
    RgbScreen > .title { margin: 0 0 1 0; }
    RgbScreen Horizontal { height: auto; padding: 1 0; border-bottom: solid $boost; }
    RgbScreen Horizontal:last-of-type { border-bottom: none; }
    RgbScreen .section-label { margin: 1 0 0 0; text-style: bold; color: $accent; }
    RgbScreen .fl { width: 8; color: $text-muted; }
    RgbScreen #kbd-ctrl-row, RgbScreen #bs-ctrl-row { border-bottom: none; }
    RgbScreen .preset-btn { min-width: 6; margin: 0 1 0 0; }
    RgbScreen #preset-row { padding: 1 0; border-bottom: none; }
    RgbScreen #br-slider-row { border-bottom: none; }
    """
    BINDINGS = [("escape", "dismiss_screen", "Back")]

    def compose(self):
        with VerticalScroll():
            with Horizontal(classes="title"):
                yield Static("RGB — KEYBOARD & BACKSTRIP", classes="section-title")
                yield StatusBadge("LIVE", variant="ok", id="rgb-sim-badge")

            yield ColorInputs(0, 200, 255)

            yield Label("BRIGHTNESS", classes="section-label")
            with Horizontal(id="br-slider-row"):
                yield Label("Br", classes="fl")
                self.br_slider = Slider(0, 255, 255, color="#ffb347", id="rgb-br-slider")
                yield self.br_slider

            yield Label("[bold $accent]COLOR PRESETS[/]", classes="section-label")
            with Horizontal(id="preset-row"):
                for name, r, g, b in COLOR_PRESETS:
                    yield Button(name, id=f"cp-{name.lower()}", classes="preset-btn")

            yield Label("KEYBOARD", classes="section-label")
            with Horizontal():
                for name in list(KEYBOARD_EFFECTS)[:4]:
                    yield Button(name[:5], id=f"ke-{name}")
            with Horizontal():
                for name in list(KEYBOARD_EFFECTS)[4:]:
                    yield Button(name[:5], id=f"ke-{name}")
            with Horizontal(id="kbd-ctrl-row"):
                yield Button("KBD ON", id="kbd-on", classes="-primary")
                yield Button("KBD OFF", id="kbd-off", classes="-danger")
                yield Button("KBD APPLY", id="kbd-apply")

            yield Label("BACKSTRIP", classes="section-label")
            with Horizontal():
                for m in BACKSTRIP_MODES[:5]:
                    yield Button(m[:5], id=f"bs-{m}")
            with Horizontal():
                for m in BACKSTRIP_MODES[5:]:
                    yield Button(m[:5], id=f"bs-{m}")
            with Horizontal(id="bs-speed-row"):
                yield Label("Speed", classes="fl")
                yield Slider(0, 255, 128, color="#39ff8c", id="bs-speed")
            with Horizontal(id="bs-ctrl-row"):
                yield Button("BS ON", id="bs-on", classes="-primary")
                yield Button("BS OFF", id="bs-off", classes="-danger")
                yield Button("BS APPLY", id="bs-apply")

    def on_mount(self):
        self._last_bs_mode = "always"
        self._kbd_effect = "static"
        self._kbd_colors: dict[str, tuple[int, int, int, int]] = {}
        self._bs_colors: dict[str, tuple[int, int, int, int]] = {}
        self._sync_br_slider()

    def action_dismiss_screen(self):
        self.dismiss()

    def _ci(self) -> ColorInputs:
        return self.query_one(ColorInputs)

    def _set_preset(self, r, g, b):
        self._ci().set_rgb(r, g, b, brightness=255)
        self._sync_br_slider()

    def _sync_br_slider(self):
        self.query_one("#rgb-br-slider", Slider).value = self._ci().brightness

    def on_slider_changed(self, event: Slider.Changed):
        if event.slider.id == "rgb-br-slider":
            ci = self._ci()
            ci._updating = True
            ci.br_inp.value = str(event.value)
            ci._br = event.value
            ci._updating = False
        elif event.slider.id == "bs-speed":
            pass

    def _update_badge(self, simulated: bool):
        badge = self.query_one("#rgb-sim-badge", StatusBadge)
        badge.set_text("SIM" if simulated else "LIVE", "warn" if simulated else "ok")

    def _save_current_kbd_color(self) -> None:
        ci = self._ci()
        self._kbd_colors[self._kbd_effect] = ci.rgb + (ci.brightness,)

    def _save_current_bs_color(self) -> None:
        ci = self._ci()
        self._bs_colors[self._last_bs_mode] = ci.rgb + (ci.brightness,)

    def _read_kbd_values(self):
        ci = self._ci()
        return ci.rgb + (ci.brightness, self._kbd_effect)

    def _read_bs_values(self):
        ci = self._ci()
        bs_br = ci.brightness * 100 // 255
        return ci.rgb + (self._last_bs_mode, self.query_one("#bs-speed", Slider).value, bs_br)

    @work(thread=True)
    def _apply_kbd(self, r: int, g: int, b: int, brightness: int, effect: str):
        try:
            result = facade.set_keyboard_rgb(r, g, b, brightness, effect)
            self.app.call_from_thread(self._update_badge, result.get("simulated", False))
        except Exception:
            pass

    @work(thread=True)
    def _apply_bs(self, on: bool, r: int, g: int, b: int, mode: str, speed: int, brightness: int):
        try:
            result = facade.set_backstrip_rgb(on, r, g, b, mode, speed, brightness)
            self.app.call_from_thread(self._update_badge, result.get("simulated", False))
        except Exception:
            pass

    def on_button_pressed(self, event: Button.Pressed):
        bid = event.button.id or ""
        if bid.startswith("cp-"):
            name = bid[3:]
            for n, r, g, b in COLOR_PRESETS:
                if n.lower() == name:
                    self._set_preset(r, g, b)
                    return
        elif bid.startswith("ke-"):
            new_effect = bid[3:]
            if new_effect != self._kbd_effect:
                self._save_current_kbd_color()
                self._kbd_effect = new_effect
                if new_effect in self._kbd_colors:
                    self._ci().set_rgb(*self._kbd_colors[new_effect])
            self._apply_kbd(*self._read_kbd_values())
        elif bid == "kbd-on":
            self._apply_kbd(*self._read_kbd_values())
        elif bid == "kbd-off":
            self._ci().set_rgb(0, 0, 0, brightness=0)
            self._apply_kbd(*self._read_kbd_values())
        elif bid == "kbd-apply":
            self._apply_kbd(*self._read_kbd_values())
        elif bid == "bs-apply":
            self._apply_bs(True, *self._read_bs_values())
        elif bid.startswith("bs-"):
            suffix = bid[3:]
            if suffix in BACKSTRIP_MODES:
                if suffix != self._last_bs_mode:
                    self._save_current_bs_color()
                    self._last_bs_mode = suffix
                    if suffix in self._bs_colors:
                        self._ci().set_rgb(*self._bs_colors[suffix])
                self._apply_bs(True, *self._read_bs_values())
            elif suffix == "on":
                self._apply_bs(True, *self._read_bs_values())
            elif suffix == "off":
                self._apply_bs(False, *self._read_bs_values())


class GtctlApp(App):
    TITLE = "gtctl"
    SUB_TITLE = "Infinix GT Book GL613"
    CSS = """
    Screen { background: #1a1b26; }
    Button { margin: 0 1; }
    .section-title { text-style: bold; color: $accent; padding: 0 1; }
    """
    BINDINGS = [
        ("1", "show_fans", "Fans"),
        ("2", "show_rgb", "RGB"),
        ("q", "quit", "Quit"),
    ]

    def on_mount(self):
        self.push_screen(FanScreen())

    def _pop_to_root(self):
        while len(self.screen_stack) > 1:
            self.pop_screen()

    def action_show_fans(self):
        self._pop_to_root()
        self.push_screen(FanScreen())

    def action_show_rgb(self):
        self._pop_to_root()
        self.push_screen(RgbScreen())


if __name__ == "__main__":
    app = GtctlApp()
    app.run()
