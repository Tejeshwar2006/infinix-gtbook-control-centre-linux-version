"""Keyboard RGB control — btop-inspired compact layout."""
from __future__ import annotations

import logging

from textual import work
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Label, Static

from app.hardware import facade
from app.hardware.usb_rgb import KEYBOARD_EFFECTS
from app.rgb.profiles import RgbProfile, list_profiles, save_profile
from app.widgets.color_picker import ColorPicker
from app.widgets.effect_bar import EffectBar
from app.widgets.slider import Slider
from app.widgets.status_badge import StatusBadge

log = logging.getLogger("gtctl.ui.kbd")

PRESETS = [
    ("Red", 255, 0, 0), ("Green", 0, 255, 0), ("Blue", 0, 0, 255),
    ("White", 255, 255, 255), ("Cyan", 0, 255, 255), ("Magenta", 255, 0, 255),
    ("Purple", 157, 77, 255), ("Amber", 255, 179, 71), ("Off", 0, 0, 0),
]


class RgbKeyboardScreen(Screen):
    CSS = """
    RgbKeyboardScreen {
        padding: 0 1;
        height: 1fr;
    }
    RgbKeyboardScreen > .section-title {
        margin: 0 0 0 0;
    }
    RgbKeyboardScreen > Horizontal {
        height: auto;
        padding: 1 0;
        border-bottom: solid $boost;
    }
    RgbKeyboardScreen > Horizontal:last-of-type {
        border-bottom: none;
    }
    RgbKeyboardScreen .preset-btn {
        min-width: 7;
        margin: 0 1 0 0;
    }
    RgbKeyboardScreen .picker-label {
        width: 8;
        color: $text-muted;
    }
    RgbKeyboardScreen #brightness-row {
        height: 1;
        margin: 1 0;
    }
    """
    BINDINGS = [("escape", "app.pop_screen", "Back")]

    def compose(self):
        with Horizontal():
            yield Static("KEYBOARD RGB", classes="section-title")
            yield StatusBadge("LIVE", variant="ok", id="kbd-sim-badge")

        with Vertical():
            yield ColorPicker(0, 200, 255, id="kbd-picker")
            with Horizontal(id="brightness-row"):
                yield Label("Brightness", classes="picker-label")
                yield Slider(0, 255, 255, color="#ffb347", id="kbd-brightness")

        with Horizontal():
            for name, r, gg, b in PRESETS:
                yield Button(name, id=f"preset-{name.lower()}", classes="preset-btn")

        with Horizontal():
            yield EffectBar(list(KEYBOARD_EFFECTS.keys()), selected="static", id="kbd-effects")

        with Horizontal():
            yield Button("Save", id="profile-save")
            yield Button("Load", id="profile-load")
            yield Static("", id="profile-list")

        with Horizontal():
            yield Button("APPLY", id="kbd-apply", classes="-primary")
            yield Button("OFF", id="kbd-off", classes="-danger")

    def on_mount(self) -> None:
        self._refresh_profile_list()

    def _refresh_profile_list(self) -> None:
        profiles = list_profiles(target="keyboard")
        text = ", ".join(p.name for p in profiles) if profiles else "(no saved profiles)"
        self.query_one("#profile-list", Static).update(f"[dim]Saved:[/] {text}")

    @work(thread=True)
    def _apply(self) -> None:
        picker = self.query_one("#kbd-picker", ColorPicker)
        r, g, b = picker.rgb
        brightness = self.query_one("#kbd-brightness", Slider).value
        effect = self.query_one("#kbd-effects", EffectBar).selected
        result = facade.set_keyboard_rgb(r, g, b, brightness, effect)
        log.info("keyboard rgb=%s brightness=%s effect=%s simulated=%s", (r, g, b), brightness, effect, result.get("simulated"))
        self.app.call_from_thread(self._update_badge, result.get("simulated", False))

    def _update_badge(self, simulated: bool) -> None:
        badge = self.query_one("#kbd-sim-badge", StatusBadge)
        badge.set_text("SIM" if simulated else "LIVE", "warn" if simulated else "ok")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        if bid.startswith("preset-"):
            name = bid.removeprefix("preset-")
            for pname, r, g, b in PRESETS:
                if pname.lower() == name:
                    self.query_one("#kbd-picker", ColorPicker).set_rgb(r, g, b)
                    self._apply()
                    return
        elif bid == "kbd-apply":
            self._apply()
        elif bid == "kbd-off":
            self.query_one("#kbd-brightness", Slider).set_value(0)
            self._apply()
        elif bid == "profile-save":
            self._save_current_profile()
        elif bid == "profile-load":
            self._load_first_profile()

    def _save_current_profile(self) -> None:
        r, g, b = self.query_one("#kbd-picker", ColorPicker).rgb
        brightness = self.query_one("#kbd-brightness", Slider).value
        effect = self.query_one("#kbd-effects", EffectBar).selected
        name = f"keyboard-{r}-{g}-{b}"
        save_profile(RgbProfile(name=name, target="keyboard", r=r, g=g, b=b, brightness=brightness, effect=effect))
        self._refresh_profile_list()
        self.notify(f"Saved profile '{name}'")

    def _load_first_profile(self) -> None:
        profiles = list_profiles(target="keyboard")
        if not profiles:
            self.notify("No saved keyboard profiles yet.", severity="warning")
            return
        p = profiles[0]
        self.query_one("#kbd-picker", ColorPicker).set_rgb(p.r, p.g, p.b)
        self.query_one("#kbd-brightness", Slider).set_value(p.brightness)
        self.query_one("#kbd-effects", EffectBar).select(p.effect)
        self._apply()

    def on_color_picker_color_changed(self, event: ColorPicker.ColorChanged) -> None:
        pass

    def on_effect_bar_effect_selected(self, event: EffectBar.EffectSelected) -> None:
        self._apply()
