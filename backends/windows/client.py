
"""GUI client for the persistent Windows wallpaper service."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

from ..base import BackendUnavailableError, WallpaperBackend


HOST = "127.0.0.1"
PORT = 47631

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200


class WindowsWallpaperBackend(WallpaperBackend):
    name = "MPV Windows Multi-Monitor Wallpaper Service"

    def _request(self, command: str, **kwargs) -> dict:
        request = {"command": command, **kwargs}

        with socket.create_connection((HOST, PORT), timeout=2) as connection:
            connection.settimeout(5)
            connection.sendall(
                json.dumps(request).encode("utf-8") + b"\n"
            )

            data = b""
            while b"\n" not in data and len(data) < 65536:
                chunk = connection.recv(4096)
                if not chunk:
                    break
                data += chunk

        if not data:
            raise BackendUnavailableError(
                "Wallpaper service returned no response."
            )

        response = json.loads(data.split(b"\n", 1)[0])

        if not response.get("ok"):
            raise BackendUnavailableError(
                response.get("error", "Wallpaper service request failed.")
            )

        return response

    def _service_available(self) -> bool:
        try:
            response = self._request("ping")
            return response.get("service") == "ASCII Wallpaper Service"
        except (OSError, ValueError, BackendUnavailableError):
            return False

    def _ensure_service(self) -> None:
        if self._service_available():
            return

        python_exe = Path(sys.executable)
        pythonw_exe = python_exe.with_name("pythonw.exe")

        executable = (
            str(pythonw_exe)
            if pythonw_exe.is_file()
            else str(python_exe)
        )

        try:
            subprocess.Popen(
                [
                    executable,
                    "-m",
                    "backends.windows.service",
                ],
                cwd=str(PROJECT_ROOT),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=(
                    DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
                ),
                close_fds=True,
            )
        except OSError as exc:
            raise BackendUnavailableError(
                f"Could not start wallpaper service: {exc}"
            ) from exc

        deadline = time.monotonic() + 8

        while time.monotonic() < deadline:
            if self._service_available():
                return
            time.sleep(0.2)

        raise BackendUnavailableError(
            "Wallpaper service did not become ready. "
            "Check the service log in AppData."
        )

    def start(self, video_path: Path) -> None:
        video_path = Path(video_path).expanduser().resolve()

        if not video_path.is_file():
            raise FileNotFoundError(
                f"Wallpaper video not found: {video_path}"
            )

        self._ensure_service()
        self._request("apply", path=str(video_path))

    def stop(self) -> None:
        if not self._service_available():
            return

        self._request("stop")

    @property
    def is_running(self) -> bool:
        if not self._service_available():
            return False

        try:
            return bool(self._request("status").get("running"))
        except (OSError, ValueError, BackendUnavailableError):
            return False
