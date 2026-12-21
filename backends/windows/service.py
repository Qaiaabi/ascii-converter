
"""Persistent Windows wallpaper service for ASCII Converter."""

from __future__ import annotations

import json
import os
import socket
import time
from pathlib import Path

from .engine import WindowsWallpaperEngine


HOST = "127.0.0.1"
PORT = 47631

APP_DATA = Path(
    os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")
) / "ASCII Converter"

CONFIG_DIR = APP_DATA / "config"
LOG_DIR = APP_DATA / "logs"
STATE_FILE = CONFIG_DIR / "wallpaper-state.json"
LOG_FILE = LOG_DIR / "wallpaper-service.log"

engine = WindowsWallpaperEngine()


def log(message: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as file:
        file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")


def save_state(video_path: Path | None) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    if video_path is None:
        STATE_FILE.unlink(missing_ok=True)
        return

    temporary = STATE_FILE.with_suffix(".tmp")
    temporary.write_text(
        json.dumps({"video_path": str(video_path)}, indent=2),
        encoding="utf-8",
    )
    temporary.replace(STATE_FILE)


def restore_wallpaper() -> None:
    if not STATE_FILE.is_file():
        return

    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        video_path = Path(state["video_path"])

        if video_path.is_file():
            engine.start(video_path)
            log(f"Restored wallpaper: {video_path}")
        else:
            log(f"Saved wallpaper file not found: {video_path}")

    except Exception as exc:
        log(f"Wallpaper restore failed: {exc}")


def handle_request(request: dict) -> dict:
    command = request.get("command")

    if command == "apply":
        video_path = Path(request["path"]).expanduser().resolve()

        if not video_path.is_file():
            return {"ok": False, "error": "Wallpaper video not found."}

        engine.start(video_path)
        save_state(video_path)
        log(f"Applied wallpaper: {video_path}")

        return {"ok": True, "running": engine.is_running}

    if command == "stop":
        engine.stop()
        save_state(None)
        log("Wallpaper stopped.")

        return {"ok": True, "running": False}

    if command == "status":
        return {
            "ok": True,
            "running": engine.is_running,
        }

    if command == "ping":
        return {"ok": True, "service": "ASCII Wallpaper Service"}

    return {"ok": False, "error": "Unknown command."}


def main() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        server.bind((HOST, PORT))
    except OSError as exc:
        log(f"Could not bind service socket: {exc}")
        return

    server.listen(8)
    server.settimeout(1)

    log("Wallpaper service started.")

    restore_wallpaper()

    try:
        while True:
            try:
                connection, address = server.accept()
            except socket.timeout:
                continue

            with connection:
                connection.settimeout(5)

                try:
                    data = b""

                    while b"\n" not in data and len(data) < 65536:
                        chunk = connection.recv(4096)
                        if not chunk:
                            break
                        data += chunk

                    request = json.loads(data.split(b"\n", 1)[0])
                    response = handle_request(request)

                except Exception as exc:
                    log(f"Request failed: {exc}")
                    response = {"ok": False, "error": str(exc)}

                try:
                    connection.sendall(
                        json.dumps(response).encode("utf-8") + b"\n"
                    )
                except OSError:
                    pass

    finally:
        engine.stop()
        server.close()
        log("Wallpaper service stopped.")


if __name__ == "__main__":
    main()

