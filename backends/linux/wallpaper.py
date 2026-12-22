"""Linux live wallpaper integration using mpvpaper."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

from ..base import BackendUnavailableError, WallpaperBackend


class LinuxWallpaperBackend(WallpaperBackend):
    name = "mpvpaper"

    def __init__(self) -> None:
        self._process: subprocess.Popen | None = None

        state_dir = Path(
            os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")
        ) / "ascii-converter"

        state_dir.mkdir(parents=True, exist_ok=True)
        self._pid_file = state_dir / "mpvpaper.pid"

    def _read_pid(self) -> int | None:
        try:
            pid = int(self._pid_file.read_text().strip())
            if pid <= 1:
                return None
            return pid
        except (OSError, ValueError):
            return None

    def _is_mpvpaper(self, pid: int) -> bool:
        try:
            cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
            return b"mpvpaper" in cmdline
        except OSError:
            return False

    def _is_process_running(self, pid: int) -> bool:
        try:
            os.kill(pid, 0)
            return self._is_mpvpaper(pid)
        except (ProcessLookupError, PermissionError):
            return False

    def start(self, video_path: Path) -> None:
        video_path = Path(video_path).expanduser().resolve()

        if not video_path.is_file():
            raise FileNotFoundError(
                f"Wallpaper video not found: {video_path}"
            )

        executable = shutil.which("mpvpaper")

        if not executable:
            raise BackendUnavailableError(
                "mpvpaper was not found. Install it using your Linux distribution's package manager."
            )

        # Stop a previous wallpaper, including one started by another app session.
        self.stop()

        self._process = subprocess.Popen(
            [
                executable,
                "-o",
                "no-audio loop-file=inf panscan=1.0",
                "ALL",
                str(video_path),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

        # The process ID is also its process-group ID.
        self._pid_file.write_text(str(self._process.pid))

        time.sleep(0.3)

        if self._process.poll() is not None:
            self._pid_file.unlink(missing_ok=True)
            self._process = None
            raise RuntimeError("mpvpaper exited unexpectedly.")

    def stop(self) -> None:
        pid = self._read_pid()

        if pid is None:
            self._pid_file.unlink(missing_ok=True)
            self._process = None
            return

        if not self._is_process_running(pid):
            self._pid_file.unlink(missing_ok=True)
            self._process = None
            return

        try:
            # Stop the entire independent process group.
            os.killpg(pid, signal.SIGTERM)

            for _ in range(30):
                if not self._is_process_running(pid):
                    break
                time.sleep(0.1)

            if self._is_process_running(pid):
                os.killpg(pid, signal.SIGKILL)

        except ProcessLookupError:
            pass

        self._pid_file.unlink(missing_ok=True)
        self._process = None

    @property
    def is_running(self) -> bool:
        pid = self._read_pid()

        if pid is None:
            return False

        if not self._is_process_running(pid):
            self._pid_file.unlink(missing_ok=True)
            return False

        return True
