"""Ayarların saklanması: %APPDATA%\\Lumune\\settings.json"""
import json
import os
from pathlib import Path

DEFAULTS = {"ip": "", "screen": "", "vivid": 0.85, "speed": 0.5, "low": 5, "high": 80, "tray_hint": False,
            "manual": False, "hue": 0.08, "sat": 0.6, "bright": 60, "white": False, "cool": 0.5,
            "mac": "", "name": "", "linked": True, "welcomed": "", "lang": ""}  # lang boşsa Windows'un dili, screen boşsa ana ekran


def path():
    return Path(os.environ.get("APPDATA") or Path.home()) / "Lumune" / "settings.json"


def load():
    try:
        saved = json.loads(path().read_text(encoding="utf-8"), parse_constant=lambda _: None)
    except (OSError, ValueError):
        saved = {}
    values = dict(DEFAULTS)
    for key, default in DEFAULTS.items():
        value = saved.get(key) if isinstance(saved, dict) else None
        if isinstance(value, (int, float) if isinstance(default, float) else type(default)):
            values[key] = value
    for key in ("vivid", "speed", "hue", "sat", "cool"):
        values[key] = min(max(float(values[key]), 0.0), 1.0)
    values["bright"] = min(max(values["bright"], 1), 100)
    values["high"] = min(max(values["high"], 1), 100)
    values["low"] = min(max(values["low"], 1), values["high"])
    return values


def save(values):
    """Disk doluysa ya da yazılamıyorsa False döner; uygulama çalışmaya devam eder."""
    target = path()
    temp = target.with_suffix(".tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        temp.write_text(json.dumps(values, indent=2), encoding="utf-8")
        os.replace(temp, target)
        return True
    except OSError:
        return False
