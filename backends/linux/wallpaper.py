"""Linux live wallpaper integration using mpvpaper."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ..base import BackendUnavailableError, WallpaperBackend


class LinuxWallpaperBackend(WallpaperBackend):
    name = "mpvpaper"

    def __init__(self) -> None:
        self._process: subprocess.Popen | None = None

    def start(self, video_path: Path) -> None:
        video_path = Path(video_path).expanduser().resolve()
        if not video_path.is_file():
            raise FileNotFoundError(f"Wallpaper video not found: {video_path}")

        executable = shutil.which("mpvpaper")
        if not executable:
            raise BackendUnavailableError(
                "mpvpaper was not found. Install it using your Linux distribution's package manager."
            )

        self.stop()
        self._process = subprocess.Popen(
            [executable, "-o", "no-audio loop-file=inf panscan=1.0", "ALL", str(video_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    def stop(self) -> None:
        process = self._process
        if process is None:
            return
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
        self._process = None

    @property
    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None
