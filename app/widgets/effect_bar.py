"""A row of mutually-exclusive effect buttons (static/breathing/wave/...)."""
from __future__ import annotations

from textual.containers import Horizontal
from textual.message import Message
from textual.widgets import Button


class EffectBar(Horizontal):
    DEFAULT_CSS = """
    EffectBar {
        height: auto;
        width: 1fr;
    }
    EffectBar Button {
        min-width: 10;
        margin: 0 1 0 0;
    }
    EffectBar Button.-selected {
        background: $accent;
        color: $background;
        text-style: bold;
    }
    """

    class EffectSelected(Message):
        def __init__(self, effect: str) -> None:
            self.effect = effect
            super().__init__()

    def __init__(self, effects: list[str], selected: str | None = None, id: str | None = None):
        super().__init__(id=id)
        self._effects = effects
        self._selected = selected or (effects[0] if effects else "")

    def compose(self):
        for name in self._effects:
            btn = Button(name.title(), id=f"effect-{name}", classes="effect-btn")
            if name == self._selected:
                btn.add_class("-selected")
            yield btn

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        if not bid.startswith("effect-"):
            return
        name = bid[len("effect-") :]
        self.select(name)
        self.post_message(self.EffectSelected(name))
        event.stop()

    def select(self, name: str) -> None:
        self._selected = name
        for btn in self.query(Button):
            btn.set_class(btn.id == f"effect-{name}", "-selected")

    @property
    def selected(self) -> str:
        return self._selected
