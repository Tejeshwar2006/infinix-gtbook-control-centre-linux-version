"""Fan curve presets + interpolation, and persistence for custom curves."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from app.config import FAN_CURVES_DIR, ensure_dirs


@dataclass
class FanCurve:
    name: str
    # list of (temp_c, fan_pct) points, sorted by temp ascending.
    points: list[tuple[int, int]] = field(default_factory=list)

    def pct_for(self, temp_c: float) -> int:
        if not self.points:
            return 50
        pts = sorted(self.points)
        if temp_c <= pts[0][0]:
            return pts[0][1]
        if temp_c >= pts[-1][0]:
            return pts[-1][1]
        for (t0, p0), (t1, p1) in zip(pts, pts[1:]):
            if t0 <= temp_c <= t1:
                if t1 == t0:
                    return p0
                ratio = (temp_c - t0) / (t1 - t0)
                return round(p0 + ratio * (p1 - p0))
        return pts[-1][1]


PRESETS: dict[str, FanCurve] = {
    "silent": FanCurve("silent", [(40, 15), (55, 25), (65, 40), (75, 60), (85, 85)]),
    "balanced": FanCurve("balanced", [(40, 25), (55, 40), (65, 55), (75, 75), (85, 100)]),
    "aggressive": FanCurve("aggressive", [(35, 40), (50, 60), (60, 80), (70, 95), (80, 100)]),
    "max": FanCurve("max", [(0, 100)]),
}


def _safe_filename(name: str) -> str:
    keep = "".join(c if c.isalnum() or c in "-_ " else "_" for c in name).strip()
    return (keep or "curve") + ".json"


def save_curve(curve: FanCurve) -> Path:
    ensure_dirs()
    path = FAN_CURVES_DIR / _safe_filename(curve.name)
    path.write_text(json.dumps(asdict(curve), indent=2))
    return path


def list_custom_curves() -> list[FanCurve]:
    ensure_dirs()
    curves = []
    for path in sorted(FAN_CURVES_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text())
            curves.append(FanCurve(name=data["name"], points=[tuple(p) for p in data["points"]]))
        except (json.JSONDecodeError, OSError, KeyError, TypeError):
            continue
    return curves


def all_curves() -> dict[str, FanCurve]:
    merged = dict(PRESETS)
    for curve in list_custom_curves():
        merged[curve.name] = curve
    return merged
