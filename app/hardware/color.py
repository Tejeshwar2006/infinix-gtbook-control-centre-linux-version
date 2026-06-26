"""RGB/HSV/HEX conversion helpers, shared by hardware packet builders and
the RGB picker widget so there's exactly one implementation of each."""
from __future__ import annotations


def clamp(value: int, lo: int = 0, hi: int = 255) -> int:
    return max(lo, min(hi, value))


def hsv_to_rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
    """h: 0-360, s/v: 0-100 -> (r, g, b) each 0-255."""
    h = h % 360
    s = max(0.0, min(100.0, s)) / 100.0
    v = max(0.0, min(100.0, v)) / 100.0
    c = v * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = v - c
    if h < 60:
        r, g, b = c, x, 0.0
    elif h < 120:
        r, g, b = x, c, 0.0
    elif h < 180:
        r, g, b = 0.0, c, x
    elif h < 240:
        r, g, b = 0.0, x, c
    elif h < 300:
        r, g, b = x, 0.0, c
    else:
        r, g, b = c, 0.0, x
    return (
        clamp(round((r + m) * 255)),
        clamp(round((g + m) * 255)),
        clamp(round((b + m) * 255)),
    )


def rgb_to_hsv(r: int, g: int, b: int) -> tuple[int, int, int]:
    """(r, g, b) each 0-255 -> (h: 0-360, s/v: 0-100)."""
    rf, gf, bf = r / 255.0, g / 255.0, b / 255.0
    mx, mn = max(rf, gf, bf), min(rf, gf, bf)
    d = mx - mn
    if mx == 0:
        return 0, 0, 0
    s = d / mx * 100
    if d == 0:
        h = 0.0
    elif mx == rf:
        h = 60 * (((gf - bf) / d) % 6)
    elif mx == gf:
        h = 60 * (((bf - rf) / d) + 2)
    else:
        h = 60 * (((rf - gf) / d) + 4)
    if h < 0:
        h += 360
    return int(round(h)), int(round(s)), int(round(mx * 100))


def hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    s = hex_str.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        raise ValueError(f"invalid hex color: {hex_str!r}")
    return tuple(int(s[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{clamp(r):02x}{clamp(g):02x}{clamp(b):02x}"
