"""Dashboard — btop-inspired compact live telemetry with quick controls."""
from __future__ import annotations

from textual.containers import Container, Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Static

from textual import work

from app.hardware import facade
from app.services import system_info
from app.widgets.sparkline import Sparkline
from app.widgets.status_badge import StatusBadge


def _gauge_bar(pct: float, width: int = 14) -> str:
    filled = round(pct / 100 * width)
    filled = max(0, min(width, filled))
    bar = "█" * filled + "░" * (width - filled)
    return bar


class _MetricCard(Vertical):
    DEFAULT_CSS = """
    _MetricCard {
        border: round $boost;
        border-title-color: $boost;
        border-title-style: bold;
        min-height: 4;
        height: auto;
        padding: 0 1;
        background: $panel;
    }
    _MetricCard > .mc-value {
        text-style: bold;
        height: 1;
    }
    _MetricCard > .mc-gauge {
        height: 1;
    }
    _MetricCard > .mc-detail {
        color: $text-muted;
        height: auto;
    }
    """

    def __init__(self, title: str, id: str = ""):
        super().__init__(id=id)
        self.border_title = title

    def compose(self):
        yield Static("", classes="mc-value", id=f"v-{self.id}")
        yield Static("", classes="mc-gauge", id=f"g-{self.id}")
        yield Static("", classes="mc-detail", id=f"d-{self.id}")


class DashboardScreen(Screen):
    CSS = """
    DashboardScreen {
        padding: 0 1;
        height: 1fr;
    }
    DashboardScreen #dash-top {
        height: auto;
    }
    DashboardScreen #metric-grid {
        layout: grid;
        grid-size: 4 2;
        grid-gutter: 1 1;
        height: auto;
    }
    DashboardScreen #sim-badge {
        dock: right;
        height: 1;
    }
    DashboardScreen #quick-actions {
        height: 1;
        margin: 1 0 0 0;
    }
    DashboardScreen #sysinfo-line {
        height: 1;
        color: $text-muted;
        margin: 1 0 0 0;
    }
    DashboardScreen Button {
        margin: 0 1 0 0;
        min-width: 10;
    }
    DashboardScreen #sparkline-row {
        height: 1;
        margin: 1 0 0 0;
        color: $text-muted;
    }
    DashboardScreen .spark-label {
        width: 8;
        color: $text-muted;
    }
    DashboardScreen .spark-graph {
        width: 1fr;
        height: 1;
    }
    """

    BINDINGS = []

    def compose(self):
        with Vertical(id="dash-top"):
            with Horizontal():
                yield Static("GT BOOK GL613", classes="section-title")
                yield StatusBadge("LIVE", variant="ok", id="sim-badge")

            with Container(id="metric-grid"):
                yield _MetricCard("CPU", id="cpu")
                yield _MetricCard("GPU", id="gpu")
                yield _MetricCard("MEMORY", id="mem")
                yield _MetricCard("FAN", id="fan")
                yield _MetricCard("BATTERY", id="batt")
                yield _MetricCard("SYSTEM", id="mode")

            with Horizontal(id="quick-actions"):
                yield Button("QUIET", id="aq-quiet", classes="-mode-quiet")
                yield Button("BALANCED", id="aq-balanced", classes="-mode-balanced")
                yield Button("GAMING", id="aq-gaming", classes="-mode-gaming")
                yield Static("", classes="dim")
                yield Button("FULL", id="aq-full", classes="-danger")
                yield Button("AUTO", id="aq-auto", classes="-success")

            with Horizontal(id="sparkline-row"):
                yield Static("GPU", classes="spark-label")
                yield Sparkline(id="spark-gpu", classes="spark-graph")
                yield Static("CPU", classes="spark-label")
                yield Sparkline(id="spark-cpu", classes="spark-graph")
                yield Static("FAN", classes="spark-label")
                yield Sparkline(id="spark-fan", classes="spark-graph")

            yield Static("", id="sysinfo-line")

    def on_mount(self) -> None:
        info = system_info.read_system_info()
        self.query_one("#sysinfo-line", Static).update(
            f"[dim]{info.hostname}[/]  |  {info.kernel}  |  "
            f"{info.distro}  |  Uptime: {system_info.format_uptime(info.uptime_secs)}"
        )

    def _set_card(self, card_id: str, value: str, gauge: str, detail: str):
        self.query_one(f"#v-{card_id}", Static).update(value)
        self.query_one(f"#g-{card_id}", Static).update(gauge)
        self.query_one(f"#d-{card_id}", Static).update(detail)

    def on_telemetry(self, data: dict) -> None:
        cpu = data["cpu"]
        gpu = data["gpu"]
        mem = data["mem"]
        batt = data["battery"]
        fan = data["fan"]
        ec = data["ec"]
        history = data["history"]

        any_sim = ec.get("simulated") or fan.get("simulated")
        badge = self.query_one("#sim-badge", StatusBadge)
        badge.set_text("SIM" if any_sim else "LIVE", "warn" if any_sim else "ok")

        cpu_temp = ec.get("cpu_temp", cpu.temp_c or 0)
        self._set_card(
            "cpu",
            f"[bold]{cpu_temp:.0f}[/][dim]C[/]",
            f"[cyan]{_gauge_bar(cpu.percent or 0)}[/]",
            f"Usage: {cpu.percent:.1f}%   Freq: {cpu.freq_mhz:.0f} MHz",
        )

        gpu_temp = ec.get("gpu_temp", (gpu.temp_c if gpu else 0) or 0)
        gpu_usage = gpu.usage_percent or 0 if gpu else 0
        gpu_detail = f"Usage: {gpu_usage:.1f}%" if gpu else "[dim]no discrete GPU[/]"
        self._set_card(
            "gpu",
            f"[bold]{gpu_temp:.0f}[/][dim]C[/]",
            f"[cyan]{_gauge_bar(gpu_usage)}[/]",
            gpu_detail,
        )

        self._set_card(
            "mem",
            f"[bold]{mem.ram_percent:.1f}[/][dim]%[/]",
            f"[green]{_gauge_bar(mem.ram_percent)}[/]",
            f"{mem.ram_used_gb:.1f} / {mem.ram_total_gb:.1f} GB   Swap: {mem.swap_percent:.0f}%",
        )

        cpu_fan_pct = (fan["cpu_fan"] / fan["cpu_fan_max"] * 100) if fan.get("cpu_fan_max") else 0
        gpu_fan_pct = (fan["gpu_fan"] / fan["gpu_fan_max"] * 100) if fan.get("gpu_fan_max") else 0
        max_fan = max(cpu_fan_pct, gpu_fan_pct)
        override = "FULL" if fan.get("fan_full") else "auto"
        self._set_card(
            "fan",
            f"[bold]{max_fan:.0f}[/][dim]%[/]",
            f"[magenta]{_gauge_bar(max_fan)}[/]",
            f"CPU {cpu_fan_pct:.0f}%   GPU {gpu_fan_pct:.0f}%   {override}",
        )

        if batt is None:
            self._set_card("batt", "[dim]N/A[/]", "", "No battery")
        else:
            charge_icon = "\U0001F50C" if batt.charging else "\U0001F50B"
            health = f" Health: {batt.health_percent:.0f}%" if batt.health_percent else ""
            self._set_card(
                "batt",
                f"[bold]{batt.percent:.0f}[/][dim]%[/] {charge_icon}",
                f"[yellow]{_gauge_bar(batt.percent or 0)}[/]",
                f"{'Charging' if batt.charging else 'Discharging'}{health}",
            )

        mode_label = fan.get("mode_label", "?")
        self._set_card("mode", f"[dim]{mode_label}[/]", "", "")

        self.query_one("#spark-cpu", Sparkline).data = list(history.get("cpu_temp").values())
        self.query_one("#spark-gpu", Sparkline).data = list(history.get("gpu_temp").values())
        self.query_one("#spark-fan", Sparkline).data = list(history.get("fan_pct").values())

    @work(thread=True)
    def _set_mode(self, mode: str) -> None:
        facade.set_mode(mode)

    @work(thread=True)
    def _set_full_fan(self, enabled: bool) -> None:
        facade.set_full_fan(enabled)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        if bid == "aq-quiet":
            self._set_mode("quiet")
        elif bid == "aq-balanced":
            self._set_mode("balanced")
        elif bid == "aq-gaming":
            self._set_mode("gaming")
        elif bid == "aq-full":
            self._set_full_fan(True)
        elif bid == "aq-auto":
            self._set_full_fan(False)
