"""Windows multi-monitor live wallpaper integration using MPV and WorkerW."""

from __future__ import annotations

import atexit
import ctypes
import shutil
import subprocess
import time
from ctypes import wintypes
from pathlib import Path

from ..base import BackendUnavailableError, WallpaperBackend


# ============================================================
# WINDOWS API
# ============================================================

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)

user32.SetThreadDpiAwarenessContext.argtypes = [wintypes.HANDLE]
user32.SetThreadDpiAwarenessContext.restype = wintypes.HANDLE

user32.FindWindowW.argtypes = [
    wintypes.LPCWSTR, wintypes.LPCWSTR
]
user32.FindWindowW.restype = wintypes.HWND

user32.FindWindowExW.argtypes = [
    wintypes.HWND, wintypes.HWND,
    wintypes.LPCWSTR, wintypes.LPCWSTR
]
user32.FindWindowExW.restype = wintypes.HWND

user32.SendMessageTimeoutW.argtypes = [
    wintypes.HWND, wintypes.UINT,
    wintypes.WPARAM, wintypes.LPARAM,
    wintypes.UINT, wintypes.UINT,
    ctypes.POINTER(ctypes.c_size_t),
]
user32.SendMessageTimeoutW.restype = wintypes.LPARAM

user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL

user32.GetWindowRect.argtypes = [
    wintypes.HWND, ctypes.POINTER(wintypes.RECT)
]
user32.GetWindowRect.restype = wintypes.BOOL

user32.CreateWindowExW.argtypes = [
    wintypes.DWORD,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.DWORD,
    ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU,
    wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.CreateWindowExW.restype = wintypes.HWND

user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.restype = wintypes.BOOL

user32.EnumDisplayMonitors.argtypes = [
    wintypes.HDC,
    ctypes.POINTER(wintypes.RECT),
    ctypes.c_void_p,
    wintypes.LPARAM,
]
user32.EnumDisplayMonitors.restype = wintypes.BOOL

kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE


# ============================================================
# STRUCTURES AND CONSTANTS
# ============================================================

WM_SPAWN_WORKER = 0x052C

WS_CHILD = 0x40000000
WS_VISIBLE = 0x10000000
WS_CLIPCHILDREN = 0x02000000
WS_CLIPSIBLINGS = 0x04000000

MONITORINFOF_PRIMARY = 1


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
        ("szDevice", wintypes.WCHAR * 32),
    ]


MonitorEnumProc = ctypes.WINFUNCTYPE(
    wintypes.BOOL,
    wintypes.HANDLE,
    wintypes.HDC,
    ctypes.POINTER(wintypes.RECT),
    wintypes.LPARAM,
)

user32.GetMonitorInfoW.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(MONITORINFOEXW),
]
user32.GetMonitorInfoW.restype = wintypes.BOOL


# ============================================================
# DPI HELPERS
# ============================================================

def _enable_thread_dpi_awareness():
    try:
        previous = user32.SetThreadDpiAwarenessContext(
            DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        )

        if not previous:
            raise BackendUnavailableError(
                "Could not enable Per-Monitor DPI Awareness V2."
            )

        return previous

    except AttributeError as exc:
        raise BackendUnavailableError(
            "Per-Monitor DPI Awareness V2 is unavailable."
        ) from exc


def _restore_thread_dpi_awareness(previous) -> None:
    if previous:
        user32.SetThreadDpiAwarenessContext(previous)


# ============================================================
# MONITOR DETECTION
# ============================================================

def _get_monitors() -> list[dict]:
    """Return all connected monitors using physical desktop coordinates."""

    monitors = []

    def callback(hmonitor, hdc, rect, data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(info)

        if not user32.GetMonitorInfoW(
            hmonitor,
            ctypes.byref(info),
        ):
            return True

        r = info.rcMonitor

        monitors.append({
            "name": info.szDevice,
            "left": r.left,
            "top": r.top,
            "right": r.right,
            "bottom": r.bottom,
            "width": r.right - r.left,
            "height": r.bottom - r.top,
            "primary": bool(
                info.dwFlags & MONITORINFOF_PRIMARY
            ),
        })

        return True

    enum_callback = MonitorEnumProc(callback)

    if not user32.EnumDisplayMonitors(
        None,
        None,
        enum_callback,
        0,
    ):
        raise BackendUnavailableError(
            "Could not enumerate connected monitors."
        )

    if not monitors:
        raise BackendUnavailableError(
            "No active monitors were detected."
        )

    monitors.sort(key=lambda m: (not m["primary"], m["name"]))

    return monitors


# ============================================================
# WORKERW
# ============================================================

def _find_worker_window() -> tuple[int, tuple[int, int, int, int]]:
    """Find the desktop WorkerW and return its physical bounds."""

    progman = user32.FindWindowW("Progman", None)

    if not progman:
        raise BackendUnavailableError(
            "Windows desktop window (Progman) was not found."
        )

    for wparam, lparam in ((0xD, 0x1), (0xD, 0x0)):
        result = ctypes.c_size_t()

        user32.SendMessageTimeoutW(
            progman,
            WM_SPAWN_WORKER,
            wparam,
            lparam,
            0,
            1000,
            ctypes.byref(result),
        )

    shell_view = user32.FindWindowExW(
        progman,
        None,
        "SHELLDLL_DefView",
        None,
    )

    if not shell_view:
        raise BackendUnavailableError(
            "Desktop icon window was not found."
        )

    worker = user32.FindWindowExW(
        progman,
        shell_view,
        "WorkerW",
        None,
    )

    if not worker:
        raise BackendUnavailableError(
            "Desktop wallpaper WorkerW was not found."
        )

    if not user32.IsWindowVisible(worker):
        raise BackendUnavailableError(
            "Desktop wallpaper WorkerW is not visible."
        )

    rect = wintypes.RECT()

    if not user32.GetWindowRect(worker, ctypes.byref(rect)):
        raise BackendUnavailableError(
            "Could not inspect WorkerW dimensions."
        )

    bounds = (
        rect.left,
        rect.top,
        rect.right,
        rect.bottom,
    )

    return int(worker), bounds


# ============================================================
# WALLPAPER BACKEND
# ============================================================

class WindowsWallpaperBackend(WallpaperBackend):
    name = "MPV Windows Multi-Monitor Wallpaper"

    def __init__(self) -> None:
        self._processes: list[subprocess.Popen] = []
        self._host_windows: list[int] = []

        atexit.register(self.stop)

    # --------------------------------------------------------
    # HOST WINDOW
    # --------------------------------------------------------

    def _create_host_window(
        self,
        parent: int,
        monitor: dict,
        worker_bounds: tuple[int, int, int, int],
    ) -> int:
        """Create a child window positioned over one monitor."""

        worker_left, worker_top, _, _ = worker_bounds

        x = monitor["left"] - worker_left
        y = monitor["top"] - worker_top

        hwnd = user32.CreateWindowExW(
            0,
            "Static",
            f"ASCII Wallpaper - {monitor['name']}",
            (
                WS_CHILD
                | WS_VISIBLE
                | WS_CLIPCHILDREN
                | WS_CLIPSIBLINGS
            ),
            x,
            y,
            monitor["width"],
            monitor["height"],
            parent,
            None,
            kernel32.GetModuleHandleW(None),
            None,
        )

        if not hwnd:
            raise BackendUnavailableError(
                f"Could not create wallpaper window for "
                f"{monitor['name']}. "
                f"Windows error: {ctypes.get_last_error()}"
            )

        return int(hwnd)

    # --------------------------------------------------------
    # START
    # --------------------------------------------------------

    def start(self, video_path: Path) -> None:
        """Start an independent MPV wallpaper on every monitor."""

        video_path = Path(video_path).expanduser().resolve()

        if not video_path.is_file():
            raise FileNotFoundError(
                f"Wallpaper video not found: {video_path}"
            )

        executable = shutil.which("mpv")

        if not executable:
            fallback = Path(r"C:\Apps\mpv\mpv.exe")

            if fallback.is_file():
                executable = str(fallback)

        if not executable:
            raise BackendUnavailableError(
                "MPV was not found. Install MPV or add it to PATH."
            )

        self.stop()

        previous_dpi_context = _enable_thread_dpi_awareness()

        try:
            monitors = _get_monitors()
            worker, worker_bounds = _find_worker_window()

            print(
                f"[ASCII WPP] Detected {len(monitors)} monitor(s)."
            )

            print(
                "[ASCII WPP] WorkerW bounds: "
                f"{worker_bounds}"
            )

            for monitor in monitors:
                print(
                    f"[ASCII WPP] {monitor['name']}: "
                    f"{monitor['width']}x{monitor['height']} "
                    f"at ({monitor['left']}, {monitor['top']})"
                )

                host = self._create_host_window(
                    worker,
                    monitor,
                    worker_bounds,
                )

                self._host_windows.append(host)

                process = subprocess.Popen(
                    [
                        executable,
                        "--no-config",
                        "--no-audio",
                        "--loop-file=inf",
                        "--keepaspect=yes",
                        "--panscan=1.0",
                        "--force-window=yes",
                        f"--wid={host}",
                        str(video_path),
                    ],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )

                self._processes.append(process)

            time.sleep(1)

            failed = [
                process for process in self._processes
                if process.poll() is not None
            ]

            if failed:
                raise RuntimeError(
                    "One or more MPV instances exited unexpectedly."
                )

            print(
                f"[ASCII WPP] Wallpaper active on "
                f"{len(self._processes)} monitor(s)."
            )

        except Exception:
            self.stop()
            raise

        finally:
            _restore_thread_dpi_awareness(previous_dpi_context)

    # --------------------------------------------------------
    # STOP
    # --------------------------------------------------------

    def stop(self) -> None:
        """Stop all MPV instances and destroy all host windows."""

        for process in self._processes:
            if process.poll() is None:
                process.terminate()

                try:
                    process.wait(timeout=3)

                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)

        self._processes.clear()

        for hwnd in reversed(self._host_windows):
            user32.DestroyWindow(hwnd)

        self._host_windows.clear()

    # --------------------------------------------------------
    # STATUS
    # --------------------------------------------------------

    @property
    def is_running(self) -> bool:
        if not self._processes:
            return False

        running = all(
            process.poll() is None
            for process in self._processes
        )

        if not running:
            self.stop()

        return running
