from backends.base import WallpaperBackend
from core.converter import CHARSETS


def test_expected_charsets_exist():
    assert {"Standard", "Dense", "Minimal", "Binary", "Blocks"} <= set(CHARSETS)


def test_linux_backend_implements_contract():
    from backends.linux.wallpaper import LinuxWallpaperBackend

    backend = LinuxWallpaperBackend()
    assert isinstance(backend, WallpaperBackend)
    assert backend.is_running is False


def test_windows_engine_implements_contract():
    from backends.windows.engine import WindowsWallpaperEngine

    engine = WindowsWallpaperEngine()
    assert isinstance(engine, WallpaperBackend)
    assert engine.is_running is False