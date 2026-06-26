"""Power profile, brightness and graphics-mode control — btop-inspired compact layout."""
from __future__ import annotations

from textual import work
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Label, Static

from app.hardware.capabilities import detect
from app.services import power_profiles as pp
from app.widgets.slider import Slider


class PowerScreen(Screen):
    CSS = """
    PowerScreen {
        padding: 0 1;
        height: 1fr;
    }
    PowerScreen > .section-title {
        margin: 0 0 0 0;
    }
    PowerScreen > Horizontal {
        height: auto;
        padding: 1 0;
        border-bottom: solid $boost;
    }
    PowerScreen > Horizontal:last-of-type {
        border-bottom: none;
    }
    PowerScreen .picker-label {
        width: 8;
        color: $text-muted;
    }
    PowerScreen Button {
        margin: 0 1 0 0;
    }
    """
    BINDINGS = [("escape", "app.pop_screen", "Back")]

    def compose(self):
        yield Static("POWER & GRAPHICS", classes="section-title")

        with Horizontal():
            yield Static("POWER PROFILE:", classes="dim")
            yield Static("", id="pp-status")

        with Horizontal(id="pp-buttons"):
            pass

        with Horizontal(id="brightness-row"):
            yield Label("Brightness", classes="picker-label")
            yield Slider(1, 100, 80, color="#ffb347", id="brightness-slider")
            yield Static("", id="brightness-status")

        with Horizontal():
            yield Static("GRAPHICS:", classes="dim")
            yield Static("", id="gfx-status")

        with Horizontal(id="gfx-buttons"):
            pass

    def on_mount(self) -> None:
        self._load_state()

    @work(thread=True)
    def _load_state(self) -> None:
        caps = detect()
        profiles = pp.list_power_profiles() if caps.power_profiles_daemon else []
        current_pp = pp.get_power_profile() if caps.power_profiles_daemon else None
        brightness = pp.get_brightness_percent() if caps.brightnessctl else None
        gfx_modes = pp.list_gfx_modes() if caps.supergfxctl else []
        current_gfx = pp.get_gfx_mode() if caps.supergfxctl else None
        self.app.call_from_thread(
            self._apply_state, caps, profiles, current_pp, brightness, gfx_modes, current_gfx
        )

    def _apply_state(self, caps, profiles, current_pp, brightness, gfx_modes, current_gfx) -> None:
        pp_box = self.query_one("#pp-buttons", Horizontal)
        pp_box.remove_children()
        if not caps.power_profiles_daemon:
            self.query_one("#pp-status", Static).update("[dim]not found[/]")
        else:
            self.query_one("#pp-status", Static).update(f"[bold]{current_pp or 'unknown'}[/]")
            for name in profiles:
                pp_box.mount(Button(name, id=f"pp-{name}", classes="-primary" if name == current_pp else ""))

        if brightness is not None:
            self.query_one("#brightness-slider", Slider).set_value(brightness)
            self.query_one("#brightness-status", Static).update(f"{brightness}%")
        else:
            self.query_one("#brightness-status", Static).update("[dim]brightnessctl not found[/]")

        gfx_box = self.query_one("#gfx-buttons", Horizontal)
        gfx_box.remove_children()
        if not caps.supergfxctl:
            self.query_one("#gfx-status", Static).update("[dim]not found[/]")
        else:
            self.query_one("#gfx-status", Static).update(f"[bold]{current_gfx or 'unknown'}[/]")
            for mode in gfx_modes:
                gfx_box.mount(Button(mode, id=f"gfx-{mode}", classes="-primary" if mode == current_gfx else ""))

    @work(thread=True)
    def _set_power_profile(self, name: str) -> None:
        pp.set_power_profile(name)
        self._load_state()

    @work(thread=True)
    def _set_gfx_mode(self, mode: str) -> None:
        pp.set_gfx_mode(mode)
        self._load_state()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        if bid.startswith("pp-"):
            self._set_power_profile(bid.removeprefix("pp-"))
        elif bid.startswith("gfx-"):
            self._set_gfx_mode(bid.removeprefix("gfx-"))

    def on_slider_changed(self, event: Slider.Changed) -> None:
        if event.slider.id == "brightness-slider":
            self._set_brightness(event.value)

    @work(thread=True, exclusive=True)
    def _set_brightness(self, pct: int) -> None:
        pp.set_brightness_percent(pct)
