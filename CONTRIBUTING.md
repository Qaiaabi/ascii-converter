# Contributing

Thanks for considering a contribution to ASCII Converter!

## Development setup

1. Install Python 3.10 or newer and FFmpeg.
2. On Linux, install `mpvpaper` to test live wallpaper integration.
3. Create and activate a virtual environment.
4. Install dependencies with `python -m pip install -r requirements.txt`.
5. Install test tools with `python -m pip install pytest`.

## Before opening a pull request

- Keep video conversion logic platform-independent in `core/`.
- Put operating-system integrations in `backends/` behind `WallpaperBackend`.
- Do not commit virtual environments, generated videos, user settings, or logs.
- Add or update tests for behavior changes.
- Run `python -m compileall -q app.py core backends services src ui tests` and `python -m pytest -q`.
- Describe the platform and desktop environment used for manual testing.

Please do not include media files unless they are small, redistributable test fixtures with clearly documented licensing.
