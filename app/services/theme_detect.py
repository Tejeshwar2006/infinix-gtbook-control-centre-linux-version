"""Desktop theme detection.

``ThemeManager`` answers two questions, best-effort, for whichever desktop
the user is running:

1. Is the desktop in dark or light mode right now?
2. What accent color (if any) has the user picked system-wide?

Both answers feed into ``app/themes/cyberpunk.py`` to pick between the
dark/light cyberpunk variants and to tint the accent color used for
highlights, glows, and the active-tab indicator. A manual override always
wins over detection (see ``app.config.Settings.theme_mode``).
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
from dataclasses import dataclass

log = logging.getLogger("gtctl.theme")

# Cyberpunk fallback accent if nothing can be detected from the desktop.
FALLBACK_ACCENT = "#00f0ff"  # neon cyan


def _run(cmd: list[str], timeout: float = 1.0) -> str | None:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if out.returncode == 0:
            return out.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


@dataclass
class DesktopTheme:
    desktop: str
    dark: bool
    accent: str | None  # hex, e.g. "#00f0ff"
    source: str  # how we determined it, for debugging/diagnostics


# GNOME's named accent colors (GNOME 46+) -> representative hex.
_GNOME_ACCENT_HEX = {
    "blue": "#3584e4", "teal": "#1c71d8", "green": "#2ec27e", "yellow": "#f6d32d",
    "orange": "#ff7800", "red": "#e01b24", "pink": "#d56199", "purple": "#9141ac",
    "slate": "#6f8396",
}


def detect_desktop_name() -> str:
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "Hyprland"
    if os.environ.get("SWAYSOCK"):
        return "Sway"
    xdg = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    if "kde" in xdg:
        return "KDE"
    if "gnome" in xdg:
        return "GNOME"
    if xdg:
        return os.environ["XDG_CURRENT_DESKTOP"]
    return "Unknown"


def _detect_gnome() -> DesktopTheme:
    dark = True
    accent = None
    scheme = _run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"])
    if scheme:
        dark = "dark" in scheme.lower()
    accent_name = _run(["gsettings", "get", "org.gnome.desktop.interface", "accent-color"])
    if accent_name:
        name = accent_name.strip("'\" ").lower()
        accent = _GNOME_ACCENT_HEX.get(name)
    return DesktopTheme("GNOME", dark, accent, "gsettings")


def _kreadconfig(group: str, key: str, file: str = "kdeglobals") -> str | None:
    return _run(["kreadconfig5", "--file", file, "--group", group, "--key", key]) or _run(
        ["kreadconfig6", "--file", file, "--group", group, "--key", key]
    )


def _detect_kde() -> DesktopTheme:
    dark = True
    scheme = _kreadconfig("General", "ColorScheme")
    if scheme:
        dark = "dark" in scheme.lower()
    accent = None
    accent_raw = _kreadconfig("General", "AccentColor")
    if accent_raw and "," in accent_raw:
        try:
            r, g, b = (int(p) for p in accent_raw.split(",")[:3])
            accent = f"#{r:02x}{g:02x}{b:02x}"
        except ValueError:
            accent = None
    if accent is None:
        sel = _kreadconfig("Colors:Selection", "BackgroundNormal")
        if sel and "," in sel:
            try:
                r, g, b = (int(p) for p in sel.split(",")[:3])
                accent = f"#{r:02x}{g:02x}{b:02x}"
            except ValueError:
                pass
    return DesktopTheme("KDE", dark, accent, "kreadconfig")


def _detect_gtk_settings_ini() -> DesktopTheme | None:
    """Fallback for window managers (Hyprland, Sway, ...) that don't run a
    full DE session bus but do have a gtk-3.0/settings.ini, which is what
    GTK-based status bars/launchers in a Hyprland+HyDE setup typically read."""
    path = os.path.expanduser("~/.config/gtk-3.0/settings.ini")
    if not os.path.exists(path):
        return None
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return None
    dark = bool(re.search(r"gtk-application-prefer-dark-theme\s*=\s*1", text))
    theme_match = re.search(r"gtk-theme-name\s*=\s*(.+)", text)
    accent = None
    if theme_match and "dracula" in theme_match.group(1).lower():
        accent = "#bd93f9"  # Dracula purple - matches the user's known Waybar theming
    return DesktopTheme(detect_desktop_name(), dark, accent, "gtk-settings.ini")


def detect() -> DesktopTheme:
    """Best-effort detection across KDE / GNOME / Hyprland(+GTK) sessions.
    Always returns a usable result; never raises."""
    name = detect_desktop_name()
    try:
        if name == "KDE":
            result = _detect_kde()
        elif name == "GNOME":
            result = _detect_gnome()
        else:
            result = _detect_gtk_settings_ini() or DesktopTheme(name, True, None, "fallback")
    except Exception as exc:  # noqa: BLE001 - detection must never crash the app
        log.debug("theme detection failed (%s), using fallback: %s", name, exc)
        result = DesktopTheme(name, True, None, "error-fallback")

    if result.accent is None:
        result.accent = FALLBACK_ACCENT
    return result


class ThemeManager:
    """Wraps detection + the user's manual override (from Settings)."""

    def __init__(self, settings) -> None:
        self.settings = settings
        self._last: DesktopTheme | None = None

    def resolve(self) -> DesktopTheme:
        detected = detect()
        mode = self.settings.theme_mode
        if mode == "dark":
            detected.dark = True
        elif mode == "light":
            detected.dark = False
        # "auto" leaves detected.dark as-is.
        if self.settings.accent_override:
            detected.accent = self.settings.accent_override
        self._last = detected
        return detected

    def cycle_mode(self) -> str:
        order = ["auto", "dark", "light"]
        idx = (order.index(self.settings.theme_mode) + 1) % len(order) if self.settings.theme_mode in order else 0
        self.settings.theme_mode = order[idx]
        self.settings.save()
        return self.settings.theme_mode
