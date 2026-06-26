"""RGB profile persistence: save/load/import/export named lighting setups
for the keyboard and backstrip, stored as small JSON files."""
from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

from app.config import PROFILES_DIR, ensure_dirs


@dataclass
class RgbProfile:
    name: str
    target: str  # "keyboard" | "backstrip"
    r: int
    g: int
    b: int
    brightness: int = 255
    effect: str = "static"
    speed: int = 128

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)

    @classmethod
    def from_json(cls, text: str) -> "RgbProfile":
        data = json.loads(text)
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)


def _safe_filename(name: str) -> str:
    keep = "".join(c if c.isalnum() or c in "-_ " else "_" for c in name).strip()
    return (keep or "profile") + ".json"


def save_profile(profile: RgbProfile) -> Path:
    ensure_dirs()
    path = PROFILES_DIR / _safe_filename(profile.name)
    path.write_text(profile.to_json())
    return path


def list_profiles(target: str | None = None) -> list[RgbProfile]:
    ensure_dirs()
    profiles = []
    for path in sorted(PROFILES_DIR.glob("*.json")):
        try:
            profile = RgbProfile.from_json(path.read_text())
        except (json.JSONDecodeError, OSError, TypeError):
            continue
        if target is None or profile.target == target:
            profiles.append(profile)
    return profiles


def delete_profile(name: str) -> bool:
    path = PROFILES_DIR / _safe_filename(name)
    if path.exists():
        path.unlink()
        return True
    return False


def export_profile(name: str, dest: Path) -> Path:
    src = PROFILES_DIR / _safe_filename(name)
    if not src.exists():
        raise FileNotFoundError(f"no such profile: {name}")
    dest = Path(dest)
    shutil.copy(src, dest)
    return dest


def import_profile(src: Path) -> RgbProfile:
    src = Path(src)
    profile = RgbProfile.from_json(src.read_text())
    save_profile(profile)
    return profile
