"""Operating-system integrations for ASCII Converter."""

from __future__ import annotations

import sys

from .base import BackendUnavailableError


def create_wallpaper_backend():
    """Create the wallpaper adapter for the current operating system."""
    if sys.platform.startswith("linux"):
        from .linux.wallpaper import LinuxWallpaperBackend
        return LinuxWallpaperBackend()
    if sys.platform == "win32":
        from .windows.wallpaper import WindowsWallpaperBackend
        return WindowsWallpaperBackend()
    raise BackendUnavailableError(
        f"Wallpaper integration is not supported on platform: {sys.platform}"
    )
