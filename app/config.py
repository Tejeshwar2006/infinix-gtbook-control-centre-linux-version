"""Central configuration: filesystem paths and persisted settings.

All user-writable state (settings, RGB profiles, fan curves, logs) lives
under ``~/.config/gtctl`` so the app never needs to write next to the
installed source.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

APP_NAME = "gtctl"

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP_NAME
PROFILES_DIR = CONFIG_DIR / "profiles"
FAN_CURVES_DIR = CONFIG_DIR / "fan_curves"
LOG_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / APP_NAME
# fall back to /tmp if XDG_STATE_HOME isn't writable
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    LOG_FILE = LOG_DIR / "gtctl.log"
    LOG_FILE.touch(exist_ok=True)
except (OSError, PermissionError):
    LOG_FILE = Path("/tmp/gtctl.log")
    LOG_FILE.touch(exist_ok=True)
SETTINGS_FILE = CONFIG_DIR / "settings.json"

DEFAULT_REFRESH_INTERVAL = 1.5  # seconds, dashboard telemetry poll


def ensure_dirs() -> None:
    for d in (CONFIG_DIR, PROFILES_DIR, FAN_CURVES_DIR, LOG_DIR):
        try:
            d.mkdir(parents=True, exist_ok=True)
        except (OSError, PermissionError):
            pass


@dataclass
class Settings:
    """Persisted user preferences (manual overrides, last-used values)."""

    theme_mode: str = "auto"      # "auto" | "dark" | "light"
    accent_override: str | None = None  # hex string, e.g. "#00f0ff"
    refresh_interval: float = DEFAULT_REFRESH_INTERVAL
    last_fan_mode: str = "balanced"
    simulate_hardware: bool = False  # force mock backend even if hw present

    @classmethod
    def load(cls) -> "Settings":
        ensure_dirs()
        if SETTINGS_FILE.exists():
            try:
                data = json.loads(SETTINGS_FILE.read_text())
                known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
                return cls(**known)
            except (json.JSONDecodeError, OSError, TypeError):
                pass
        return cls()

    def save(self) -> None:
        ensure_dirs()
        try:
            SETTINGS_FILE.write_text(json.dumps(asdict(self), indent=2))
        except OSError:
            pass
