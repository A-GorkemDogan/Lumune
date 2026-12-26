"""Ayarların saklanması: %APPDATA%\\Lumune\\settings.json"""
import json
import os
import time
from pathlib import Path

DEFAULTS = {"ip": "", "screen": "", "vivid": 0.85, "speed": 0.5, "low": 5, "high": 80, "tray_hint": False,
            "manual": False, "hue": 0.08, "sat": 0.6, "bright": 60, "white": False, "cool": 0.5,
            "flow": False, "colors": "", "pace": 8.0,  # akış: "ton,canlılık;..." ve renk başına saniye
            "sets": [], "set": "",  # kullanıcının adıyla kaydettiği akışlar ve dizili renklerin geldiği takım
            "mac": "", "name": "", "linked": True, "welcomed": "", "lang": "",  # lang boşsa Windows'un dili, screen boşsa ana ekran
            "seen": ""}  # Lumune sürmezken lambanın son görülen ışığı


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
    values["pace"] = min(max(float(values["pace"]), 1.0), 300.0)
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
        for wait in (0.02, 0.1, None):
            try:
                os.replace(temp, target)
                return True
            except PermissionError:  # virüs tarayıcısı dosyayı bir an tutuyor olabilir
                if wait is None:
                    raise
                time.sleep(wait)
    except OSError:
        return False
