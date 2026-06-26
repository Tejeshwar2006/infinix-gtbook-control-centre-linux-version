"""Help overlay with keybindings and capability summary."""
from __future__ import annotations

from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, DataTable, Static

from app.hardware.capabilities import detect

KEYBINDINGS = [
    ("q", "Quit"),
    ("r", "Force refresh telemetry"),
    ("t", "Cycle theme (auto / dark / light)"),
    ("d", "Dashboard"),
    ("c", "Keyboard RGB"),
    ("b", "Backstrip RGB"),
    ("f", "Fan control"),
    ("p", "Power profiles"),
    ("?", "This help screen"),
    ("ctrl+p", "Command palette"),
    ("escape", "Back / close"),
]


class HelpScreen(ModalScreen):
    CSS = """
    HelpScreen {
        align: center middle;
    }
    HelpScreen > Vertical {
        width: 64;
        height: auto;
        border: round $primary;
        background: $panel;
        padding: 1 2;
    }
    HelpScreen DataTable {
        height: auto;
        margin: 1 0;
    }
    """
    BINDINGS = [("escape", "dismiss", "Close")]

    def compose(self):
        with Vertical():
            yield Static("[bold]gtctl \u2014 keybindings & capabilities[/]", classes="section-title")
            yield DataTable(id="keys-table", zebra_stripes=True)
            yield Static("", id="caps-summary")
            yield Button("Close", id="close-help", classes="-primary")

    def on_mount(self) -> None:
        table = self.query_one("#keys-table", DataTable)
        table.add_columns("Key", "Action")
        for key, action in KEYBINDINGS:
            table.add_row(key, action)

        caps = detect()
        lines = [
            f"EC debugfs: {'yes' if caps.ec_debugfs else 'no'}",
            f"ACPI call (fan/mode): {'yes' if caps.acpi_call else 'no'}",
            f"USB RGB device: {'yes' if caps.usb_device else 'no'}",
            f"Serial backstrip: {'yes' if caps.serial_backstrip else 'no'}",
            f"lm-sensors: {'yes' if caps.lm_sensors else 'no'}",
            f"power-profiles-daemon: {'yes' if caps.power_profiles_daemon else 'no'}",
        ]
        if caps.fully_simulated:
            lines.append("\n[bold yellow]No real hardware detected \u2014 running fully simulated.[/]")
        self.query_one("#caps-summary", Static).update("\n".join(lines))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "close-help":
            self.dismiss()
