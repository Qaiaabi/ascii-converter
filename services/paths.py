"""Centralized project and writable application data paths."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _user_data_root() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "ASCII Converter"


# Development remains portable inside the checkout. Frozen releases keep
# mutable data outside the installation directory (e.g. Program Files).
APP_DATA_DIR = _user_data_root() if getattr(sys, "frozen", False) else PROJECT_ROOT
INPUT_DIR = APP_DATA_DIR / "input"
OUTPUT_DIR = APP_DATA_DIR / "output"
CONFIG_DIR = APP_DATA_DIR / "config"
SETTINGS_FILE = CONFIG_DIR / "settings.json"


def ensure_data_dirs() -> None:
    for directory in (INPUT_DIR, OUTPUT_DIR, CONFIG_DIR):
        directory.mkdir(parents=True, exist_ok=True)
