"""Small OS detection helpers used by the application and diagnostics."""

from __future__ import annotations

import platform
import sys


def current_platform() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform == "darwin":
        return "macos"
    return platform.system().lower() or "unknown"
