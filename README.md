# ASCII Converter

ASCII Converter is an open-source desktop application for converting videos into colorful ASCII animations and managing them as live wallpapers.

![Version](https://img.shields.io/badge/version-1.0.0--alpha.3-badge)
![License](https://img.shields.io/badge/license-MIT-green)
![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20Windows-blue)

> **Pre-release notice:** this project is under active development. Linux video conversion and the `mpvpaper` integration are implemented. Windows GUI/video conversion are intended to work, but Windows live wallpaper is not implemented in this alpha release. macOS is not currently supported.

## Features

- PySide6 desktop interface with responsive pages and multiple themes.
- Video-to-ASCII conversion with configurable character density, output FPS, and character set.
- Color-preserving ASCII rendering and MP4 output through FFmpeg.
- Converted-video library and preview.
- Linux live wallpaper integration through `mpvpaper`.
- Windows wallpaper backend placeholder that reports the feature as unavailable rather than pretending it works.
- Optional `yt-dlp` workflow for videos the user owns or is authorized to download.
- Persistent conversion and appearance preferences.

## Technology

- Python 3.10+
- PySide6
- OpenCV, NumPy, Pillow
- FFmpeg (external executable)
- `mpvpaper` on supported Linux Wayland desktops

## Quick start — Linux

Install system dependencies first. On Arch/BlackArch:

```bash
sudo pacman -S ffmpeg mpvpaper grim ttf-dejavu
```

Then from the project directory:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
./run.sh
```

`grim` is optional and is only used by the desktop color-sampling feature. `mpvpaper` is required for live wallpaper.

## Quick start — Windows

Install Python 3.10+ and FFmpeg, and ensure `ffmpeg.exe` is available on `PATH`. Then run in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
.\run.ps1
```

The GUI and video conversion can be exercised on Windows. Live wallpaper is explicitly unavailable in this alpha build.

## Run tests

```bash
python -m pip install pytest
python -m compileall -q app.py core backends services src ui tests
python -m pytest -q
```

## Project layout

- `core/` — platform-independent video conversion.
- `backends/` — operating-system detection and wallpaper adapters.
- `services/` — application data paths and shared services.
- `ui/` — PySide6 interface and themes.
- `src/` — compatibility imports for the earlier project layout.
- `tests/` — automated checks.
- `packaging/` — initial packaging scripts and notes.

## Data and privacy

In a source checkout, input videos, converted output, and settings are stored under the project directory. In a frozen build, writable application data is stored in the user's application-data location. Do not commit personal videos, generated output, local settings, logs, or virtual environments.

The optional YouTube workflow uses `yt-dlp`. Only download content that you own or are authorized to download, and comply with the relevant website terms and applicable law.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports should include the app version, operating system, desktop environment, reproduction steps, and relevant log output. Do not attach private media unnecessarily.

## License

ASCII Converter is licensed under the [MIT License](LICENSE).

## Current release notes — 1.0.0-alpha.3

- Hardened conversion input validation and FFmpeg failure reporting.
- Conversion writes to a temporary output and only publishes the final file after successful encoding.
- Settings writes are atomic to reduce the risk of corrupting preferences after an interrupted write.
- Temporary YouTube downloads and desktop color samples now use centralized application paths.
- Added MIT license, contribution guidance, security policy, issue templates, and CI workflow.
- Windows live wallpaper remains unimplemented and must not be advertised as supported yet.
