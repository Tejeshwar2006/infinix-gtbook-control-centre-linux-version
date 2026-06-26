"""Fan / performance mode control — btop-inspired compact layout."""
from __future__ import annotations

import logging

from textual import work
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Label, Static

from app.fancontrol.curves import PRESETS
from app.hardware import facade
from app.widgets.gauge import Gauge
from app.widgets.slider import Slider
from app.widgets.status_badge import StatusBadge

log = logging.getLogger("gtctl.ui.fans")


class FanScreen(Screen):
    CSS = """
    FanScreen {
        padding: 0 1;
        height: 1fr;
    }
    FanScreen > .section-title {
        margin: 0 0 1 0;
    }
    FanScreen > Horizontal {
        height: auto;
        padding: 1 0;
        border-bottom: solid $boost;
    }
    FanScreen > Horizontal:last-of-type {
        border-bottom: none;
    }
    FanScreen > Gauge {
        padding: 1 0;
        border-bottom: solid $boost;
    }
    FanScreen .mode-btn {
        min-width: 12;
        margin: 0 1 0 0;
    }
    FanScreen Button {
        margin: 0 1 0 0;
    }
    FanScreen #fan-status {
        height: 1;
        color: $text-muted;
    }
    FanScreen .picker-label {
        width: 6;
        color: $text-muted;
    }
    FanScreen #custom-cpu-slider, FanScreen #custom-gpu-slider {
        width: 1fr;
    }
    """
    BINDINGS = [("escape", "app.pop_screen", "Back")]

    def compose(self):
        with Horizontal():
            yield Static("FANS & PERFORMANCE", classes="section-title")
            yield StatusBadge("LIVE", variant="ok", id="fan-sim-badge")

        with Horizontal():
            yield Button("QUIET", id="mode-quiet", classes="-mode-quiet mode-btn")
            yield Button("BALANCED", id="mode-balanced", classes="-mode-balanced mode-btn")
            yield Button("GAMING", id="mode-gaming", classes="-mode-gaming mode-btn")
            yield Static("", id="fan-status")

        yield Gauge(label="CPU", suffix="%", warn_at=85, crit_at=97, id="cpu-fan-gauge")
        yield Gauge(label="GPU", suffix="%", warn_at=85, crit_at=97, id="gpu-fan-gauge")

        with Horizontal():
            yield Button("FULL SPEED", id="fan-full", classes="-danger")
            yield Button("AUTO", id="fan-auto", classes="-success")
            yield Static("│", classes="dim")
            for name in PRESETS:
                yield Button(name.title(), id=f"preset-{name}")

        with Horizontal():
            yield Static("CUSTOM", classes="dim")
            yield Label("CPU%", classes="picker-label")
            yield Slider(0, 100, 100, color="#00f0ff", id="custom-cpu-slider")
            yield Label("GPU%", classes="picker-label")
            yield Slider(0, 100, 100, color="#9d4dff", id="custom-gpu-slider")
            yield Button("APPLY", id="apply-custom", classes="-primary")

    def on_mount(self) -> None:
        self.refresh_state()

    def on_telemetry(self, data: dict) -> None:
        self.refresh_state(data["fan"])

    @work(thread=True)
    def refresh_state(self, fan: dict | None = None) -> None:
        fan = fan or facade.read_fan_state()
        self.app.call_from_thread(self._apply_state, fan)

    def _apply_state(self, fan: dict) -> None:
        cpu_pct = (fan["cpu_fan"] / fan["cpu_fan_max"] * 100) if fan.get("cpu_fan_max") else 0
        gpu_pct = (fan["gpu_fan"] / fan["gpu_fan_max"] * 100) if fan.get("gpu_fan_max") else 0
        self.query_one("#cpu-fan-gauge", Gauge).percent = cpu_pct
        self.query_one("#gpu-fan-gauge", Gauge).percent = gpu_pct
        mode_label = fan.get("mode_label", "?")
        override = "FULL" if fan.get("fan_full") else "AUTO"
        self.query_one("#fan-status", Static).update(
            f"Mode: [bold]$accent {mode_label}$[/]  |  Override: [bold]{override}[/]"
        )
        badge = self.query_one("#fan-sim-badge", StatusBadge)
        badge.set_text("SIM" if fan.get("simulated") else "LIVE", "warn" if fan.get("simulated") else "ok")

    @work(thread=True)
    def _apply_mode(self, mode: str) -> None:
        result = facade.set_mode(mode)
        log.info("mode -> %s (simulated=%s)", mode, result.get("simulated"))
        self.refresh_state()

    @work(thread=True)
    def _apply_full_fan(self, enabled: bool) -> None:
        result = facade.set_full_fan(enabled)
        log.info("fan full=%s (simulated=%s)", enabled, result.get("simulated"))
        self.refresh_state()

    @work(thread=True)
    def _apply_custom(self, cpu_pct: int, gpu_pct: int) -> None:
        result = facade.set_custom_fan(cpu_pct, gpu_pct)
        log.info("custom fan cpu=%s gpu=%s (simulated=%s)", cpu_pct, gpu_pct, result.get("simulated"))
        self.refresh_state()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        if bid.startswith("mode-"):
            self._apply_mode(bid.removeprefix("mode-"))
        elif bid == "fan-full":
            self._apply_full_fan(True)
        elif bid == "fan-auto":
            self._apply_full_fan(False)
        elif bid.startswith("preset-"):
            preset = PRESETS[bid.removeprefix("preset-")]
            _, pct = preset.points[-1]
            self.query_one("#custom-cpu-slider", Slider).set_value(pct)
            self.query_one("#custom-gpu-slider", Slider).set_value(pct)
            self._apply_custom(pct, pct)
        elif bid == "apply-custom":
            cpu_pct = self.query_one("#custom-cpu-slider", Slider).value
            gpu_pct = self.query_one("#custom-gpu-slider", Slider).value
            self._apply_custom(cpu_pct, gpu_pct)
