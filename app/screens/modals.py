"""Small reusable modal dialogs."""
from __future__ import annotations

from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Static


class ConfirmModal(ModalScreen[bool]):
    CSS = """
    ConfirmModal {
        align: center middle;
    }
    ConfirmModal > Vertical {
        width: 50;
        height: auto;
        border: round $warning;
        background: $panel;
        padding: 1 2;
    }
    """
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, message: str, confirm_label: str = "Confirm", danger: bool = False):
        super().__init__()
        self._message = message
        self._confirm_label = confirm_label
        self._danger = danger

    def compose(self):
        with Vertical():
            yield Static(self._message)
            with Horizontal():
                yield Button(self._confirm_label, id="confirm", classes="-danger" if self._danger else "-primary")
                yield Button("Cancel", id="cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "confirm")

    def action_cancel(self) -> None:
        self.dismiss(False)


class TextInputModal(ModalScreen[str | None]):
    CSS = """
    TextInputModal {
        align: center middle;
    }
    TextInputModal > Vertical {
        width: 50;
        height: auto;
        border: round $primary;
        background: $panel;
        padding: 1 2;
    }
    """
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, prompt: str, default: str = ""):
        super().__init__()
        self._prompt = prompt
        self._default = default

    def compose(self):
        with Vertical():
            yield Static(self._prompt)
            yield Input(value=self._default, id="text-input")
            with Horizontal():
                yield Button("OK", id="ok", classes="-primary")
                yield Button("Cancel", id="cancel")

    def on_mount(self) -> None:
        self.query_one("#text-input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ok":
            self.dismiss(self.query_one("#text-input", Input).value)
        else:
            self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)
