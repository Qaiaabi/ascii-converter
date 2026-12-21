from pathlib import Path

from core.converter import CHARSETS, find_font
from backends.base import WallpaperBackend


def test_expected_charsets_exist():
    assert {"Standard", "Dense", "Minimal", "Binary", "Blocks"} <= set(CHARSETS)


def test_linux_backend_implements_contract():
    from backends.linux.wallpaper import LinuxWallpaperBackend

    backend = LinuxWallpaperBackend()
    assert isinstance(backend, WallpaperBackend)
    assert backend.is_running is False


def test_windows_backend_reports_not_implemented():
    from backends.windows.wallpaper import WindowsWallpaperBackend
    from backends.base import BackendUnavailableError

    backend = WindowsWallpaperBackend()
    try:
        backend.start(Path("nonexistent.mp4"))
    except BackendUnavailableError as exc:
        assert "not implemented" in str(exc).lower()
    else:
        raise AssertionError("Windows backend must clearly report unsupported live wallpaper")
