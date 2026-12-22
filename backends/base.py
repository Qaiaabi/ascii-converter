"""Common contract for operating-system wallpaper integrations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class BackendUnavailableError(RuntimeError):
    """Raised when a platform integration is unavailable or incomplete."""


class WallpaperBackend(ABC):
    name = "Unknown"

    @abstractmethod
    def start(self, video_path: Path) -> None:
        """Start displaying a video as the desktop wallpaper."""

    @abstractmethod
    def stop(self) -> None:
        """Stop the wallpaper process managed by this application."""

    @property
    @abstractmethod
    def is_running(self) -> bool:
        """Whether this backend currently manages an active wallpaper."""
