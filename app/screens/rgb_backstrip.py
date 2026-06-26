"""Backstrip (chassis underglow) RGB control — btop-inspired compact layout."""
from __future__ import annotations

import logging

from textual import work
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Label, Static

from app.hardware import facade
from app.hardware.serial_backstrip import BACKSTRIP_MODES
from app.rgb.profiles import RgbProfile, list_profiles, save_profile
from app.widgets.color_picker import ColorPicker
from app.widgets.effect_bar import EffectBar
from app.widgets.slider import Slider
from app.widgets.status_badge import StatusBadge

log = logging.getLogger("gtctl.ui.backstrip")


class RgbBackstripScreen(Screen):
    CSS = """
    RgbBackstripScreen {
        padding: 0 1;
        height: 1fr;
    }
    RgbBackstripScreen > .section-title {
        margin: 0 0 0 0;
    }
    RgbBackstripScreen > Horizontal {
        height: auto;
        padding: 1 0;
        border-bottom: solid $boost;
    }
    RgbBackstripScreen > Horizontal:last-of-type {
        border-bottom: none;
    }
    RgbBackstripScreen #speed-row, RgbBackstripScreen #bright-row {
        height: 1;
        margin: 1 0;
    }
    RgbBackstripScreen .picker-label {
        width: 8;
        color: $text-muted;
    }
    """
    BINDINGS = [("escape", "app.pop_screen", "Back")]

    def compose(self):
        with Horizontal():
            yield Static("BACKSTRIP LIGHTING", classes="section-title")
            yield StatusBadge("LIVE", variant="ok", id="bs-sim-badge")

        with Vertical():
            yield ColorPicker(180, 0, 255, id="bs-picker")
            with Horizontal(id="bright-row"):
                yield Label("Brightness", classes="picker-label")
                yield Slider(0, 100, 100, color="#ffb347", id="bs-brightness")
            with Horizontal(id="speed-row"):
                yield Label("Speed", classes="picker-label")
                yield Slider(0, 255, 128, color="#39ff8c", id="bs-speed")

        with Horizontal():
            yield EffectBar(BACKSTRIP_MODES, selected="always", id="bs-modes")

        with Horizontal():
            yield Button("Save", id="bs-profile-save")
            yield Button("Load", id="bs-profile-load")
            yield Static("", id="bs-profile-list")

        with Horizontal():
            yield Button("ON", id="bs-on", classes="-primary")
            yield Button("OFF", id="bs-off", classes="-danger")

    def on_mount(self) -> None:
        self._refresh_profile_list()

    def _refresh_profile_list(self) -> None:
        profiles = list_profiles(target="backstrip")
        text = ", ".join(p.name for p in profiles) if profiles else "(no saved profiles)"
        self.query_one("#bs-profile-list", Static).update(f"[dim]Saved:[/] {text}")

    @work(thread=True)
    def _apply(self, on: bool) -> None:
        r, g, b = self.query_one("#bs-picker", ColorPicker).rgb
        mode = self.query_one("#bs-modes", EffectBar).selected
        speed = self.query_one("#bs-speed", Slider).value
        brightness = self.query_one("#bs-brightness", Slider).value
        result = facade.set_backstrip_rgb(on, r, g, b, mode, speed, brightness)
        log.info("backstrip on=%s rgb=%s mode=%s simulated=%s", on, (r, g, b), mode, result.get("simulated"))
        self.app.call_from_thread(self._update_badge, result.get("simulated", False))

    def _update_badge(self, simulated: bool) -> None:
        badge = self.query_one("#bs-sim-badge", StatusBadge)
        badge.set_text("SIM" if simulated else "LIVE", "warn" if simulated else "ok")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        if bid == "bs-on":
            self._apply(True)
        elif bid == "bs-off":
            self._apply(False)
        elif bid == "bs-profile-save":
            r, g, b = self.query_one("#bs-picker", ColorPicker).rgb
            mode = self.query_one("#bs-modes", EffectBar).selected
            speed = self.query_one("#bs-speed", Slider).value
            name = f"backstrip-{r}-{g}-{b}"
            save_profile(RgbProfile(name=name, target="backstrip", r=r, g=g, b=b, effect=mode, speed=speed))
            self._refresh_profile_list()
            self.notify(f"Saved profile '{name}'")
        elif bid == "bs-profile-load":
            profiles = list_profiles(target="backstrip")
            if not profiles:
                self.notify("No saved backstrip profiles yet.", severity="warning")
                return
            p = profiles[0]
            self.query_one("#bs-picker", ColorPicker).set_rgb(p.r, p.g, p.b)
            self.query_one("#bs-modes", EffectBar).select(p.effect)
            self.query_one("#bs-speed", Slider).set_value(p.speed)
            self._apply(True)

    def on_effect_bar_effect_selected(self, event: EffectBar.EffectSelected) -> None:
        self._apply(True)
