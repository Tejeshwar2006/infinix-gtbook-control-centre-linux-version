"""InfinixTUI — btop/tuf-inspired hardware control center."""
from __future__ import annotations

import logging

from textual import work
from textual.app import App
from textual.containers import Container, Horizontal
from textual.widgets import Footer, Header, Static

from app.config import Settings
from app.hardware import capabilities as caps_mod
from app.hardware import facade
from app.logging_setup import setup_logging
from app.monitoring.history import TelemetryHistory
from app.screens.dashboard import DashboardScreen
from app.screens.fans import FanScreen
from app.screens.help import HelpScreen
from app.screens.power import PowerScreen
from app.screens.rgb_backstrip import RgbBackstripScreen
from app.screens.rgb_keyboard import RgbKeyboardScreen
from app.services import sensors
from app.services.theme_detect import ThemeManager
from app.themes.cyberpunk import GLOBAL_CSS, WIDGET_CSS, build_dark_theme, build_light_theme

log = logging.getLogger("gtctl.app")

NAV_ITEMS = [
    ("d", "DASHBOARD", "show_dashboard"),
    ("f", "FANS", "show_fans"),
    ("c", "KBD RGB", "show_keyboard_rgb"),
    ("b", "BACKSTRIP", "show_backstrip_rgb"),
    ("p", "POWER", "show_power"),
    ("?", "HELP", "show_help"),
]


class NavBar(Horizontal):
    DEFAULT_CSS = """
    NavBar {
        height: 1;
        width: 1fr;
        background: $panel;
        border-top: solid $primary;
        align: center middle;
        padding: 0 1;
    }
    NavBar .nav-tab {
        height: 1;
        padding: 0 1;
        color: $text-muted;
    }
    NavBar .nav-tab:hover {
        color: $primary;
        text-style: bold;
    }
    NavBar .nav-tab.-active {
        color: $primary;
        text-style: bold;
        background: $boost;
    }
    NavBar .nav-sep {
        color: $boost;
        width: 1;
        height: 1;
    }
    """

    def __init__(self, app_ref: App, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._app_ref = app_ref
        self._tabs: list[Static] = []

    def compose(self):
        for i, (key, label, action) in enumerate(NAV_ITEMS):
            if i > 0:
                yield Static("│", classes="nav-sep")
            tab = Static(f"[bold $accent]{key}[/] {label}", classes="nav-tab")
            tab._action = action
            self._tabs.append(tab)
            yield tab

    def set_active(self, action: str) -> None:
        for tab in self._tabs:
            act = getattr(tab, "_action", "")
            tab.set_class(act == action, "-active")

    def on_click(self, event) -> None:
        for tab in self._tabs:
            if tab.region and tab.region.contains(event.x, event.y):
                act = getattr(tab, "_action", "")
                if act == "show_help":
                    self._app_ref.push_screen(HelpScreen())
                else:
                    getattr(self._app_ref, f"action_{act}", lambda: None)()


class InfinixTUI(App):
    TITLE = "gtctl"
    SUB_TITLE = "Infinix GT Book GL613 Control Center"
    CSS = GLOBAL_CSS + WIDGET_CSS
    COMMAND_PALETTE_BINDING = "ctrl+k"

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("r", "refresh_now", "Refresh"),
        ("t", "cycle_theme", "Theme"),
        ("d", "show_dashboard", "Dashboard"),
        ("c", "show_keyboard_rgb", "Kbd RGB"),
        ("b", "show_backstrip_rgb", "Backstrip"),
        ("f", "show_fans", "Fans"),
        ("p", "show_power", "Power"),
        ("question_mark", "show_help", "Help"),
    ]

    def __init__(self, *, debug: bool = False, force_simulate: bool = False):
        super().__init__()
        setup_logging(debug)
        self.settings = Settings.load()
        if force_simulate:
            self.settings.simulate_hardware = True
        caps_mod.force_simulated_mode(self.settings.simulate_hardware)
        self.theme_manager = ThemeManager(self.settings)
        self.history = TelemetryHistory(capacity=60)

        self._dashboard = DashboardScreen()
        self._fan_screen = FanScreen()
        self._kbd_screen = RgbKeyboardScreen()
        self._backstrip_screen = RgbBackstripScreen()
        self._power_screen = PowerScreen()

    def on_mount(self) -> None:
        caps = caps_mod.detect(force=True)
        if caps.fully_simulated:
            self.notify(
                "No supported hardware detected \u2014 running in simulation mode.",
                severity="warning",
                timeout=6,
            )
        self.apply_theme()
        self.push_screen(self._dashboard)
        self.set_interval(self.settings.refresh_interval, self._poll_once)
        self._poll_once()

    def compose(self):
        yield Header(show_clock=True)
        with Container(id="app-container"):
            yield Container(id="content-area")
        yield NavBar(self)
        yield Footer()

    def apply_theme(self) -> None:
        resolved = self.theme_manager.resolve()
        accent_tag = (resolved.accent or "00f0ff").lstrip("#")
        if resolved.dark:
            theme = build_dark_theme(resolved.accent or "#00f0ff")
            theme.name = f"gtctl-dark-{accent_tag}"
        else:
            theme = build_light_theme(resolved.accent or "#3da5ff")
            theme.name = f"gtctl-light-{accent_tag}"
        self.register_theme(theme)
        self.theme = theme.name
        log.info("theme applied: desktop=%s dark=%s accent=%s", resolved.desktop, resolved.dark, resolved.accent)

    def action_cycle_theme(self) -> None:
        mode = self.theme_manager.cycle_mode()
        self.apply_theme()
        self.notify(f"Theme mode: {mode}")

    def _goto(self, screen) -> None:
        while len(self.screen_stack) > 1:
            self.pop_screen()
        if screen is not self.screen:
            self.push_screen(screen)
        self._update_nav(screen)

    def _update_nav(self, screen) -> None:
        navbar = self.query_one(NavBar)
        mapping = {
            self._dashboard: "show_dashboard",
            self._fan_screen: "show_fans",
            self._kbd_screen: "show_keyboard_rgb",
            self._backstrip_screen: "show_backstrip_rgb",
            self._power_screen: "show_power",
        }
        action = mapping.get(screen, "show_dashboard")
        navbar.set_active(action)

    def action_show_dashboard(self) -> None:
        self._goto(self._dashboard)

    def action_show_keyboard_rgb(self) -> None:
        self._goto(self._kbd_screen)

    def action_show_backstrip_rgb(self) -> None:
        self._goto(self._backstrip_screen)

    def action_show_fans(self) -> None:
        self._goto(self._fan_screen)

    def action_show_power(self) -> None:
        self._goto(self._power_screen)

    def action_show_help(self) -> None:
        self.push_screen(HelpScreen())

    def action_refresh_now(self) -> None:
        caps_mod.detect(force=True)
        self._poll_once()
        self.notify("Refreshed")

    @work(thread=True, exclusive=True, group="telemetry")
    def _poll_once(self) -> None:
        try:
            cpu = sensors.read_cpu()
            gpu = sensors.read_gpu()
            mem = sensors.read_memory()
            battery = sensors.read_battery()
            fan = facade.read_fan_state()
            ec = facade.read_telemetry()
        except Exception:
            log.exception("telemetry poll failed")
            return
        self.call_from_thread(self._apply_telemetry, cpu, gpu, mem, battery, fan, ec)

    def _apply_telemetry(self, cpu, gpu, mem, battery, fan, ec) -> None:
        self.history.push("cpu_temp", ec.get("cpu_temp") or cpu.temp_c or 0)
        self.history.push("gpu_temp", ec.get("gpu_temp") or (gpu.temp_c if gpu else 0) or 0)
        self.history.push("mem_percent", mem.ram_percent)
        self.history.push("batt_percent", battery.percent if battery else 0)
        cpu_fan_pct = (fan["cpu_fan"] / fan["cpu_fan_max"] * 100) if fan.get("cpu_fan_max") else 0
        self.history.push("fan_pct", cpu_fan_pct)

        data = {
            "cpu": cpu, "gpu": gpu, "mem": mem, "battery": battery,
            "fan": fan, "ec": ec, "history": self.history,
        }
        screen = self.screen
        if hasattr(screen, "on_telemetry"):
            try:
                screen.on_telemetry(data)
            except Exception:
                log.exception("on_telemetry handler failed for %s", screen)
