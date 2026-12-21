"""Windows wallpaper integration placeholder.

The application GUI and conversion engine are cross-platform. A dedicated
Windows live-wallpaper host is intentionally not emulated with an unreliable
window-parenting trick; it will be implemented and tested as a separate backend.
"""

from __future__ import annotations

from pathlib import Path

from ..base import BackendUnavailableError, WallpaperBackend


class WindowsWallpaperBackend(WallpaperBackend):
    name = "Windows wallpaper host"

    def start(self, video_path: Path) -> None:
        raise BackendUnavailableError(
            "Windows live wallpaper is not implemented in this alpha build. "
            "Video conversion and library management are available; Windows wallpaper support is planned."
        )

    def stop(self) -> None:
        return None

    @property
    def is_running(self) -> bool:
        return False
