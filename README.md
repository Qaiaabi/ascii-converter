# ASCII Converter

**ASCII Converter** is an open-source desktop application for converting videos into colorful ASCII animations and managing them as live wallpapers.

![Version](https://img.shields.io/badge/version-1.0.0--alpha.3-badge)
![License](https://img.shields.io/badge/license-MIT-green)
![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20Windows-blue)

> **Pre-release notice:** This project is under active development. Linux video conversion and `mpvpaper` integration are implemented. Windows GUI and video conversion are intended to work, but Windows live wallpaper is not implemented in this alpha release. macOS is not currently supported.

## Features

- PySide6 desktop interface with responsive pages and multiple themes.
- Video-to-ASCII conversion with configurable character density, output FPS, and character set.
- Color-preserving ASCII rendering and MP4 output through FFmpeg.
- Converted-video library and preview.
- Linux live wallpaper integration through `mpvpaper`.
- Windows wallpaper backend placeholder that reports the feature as unavailable.
- Optional `yt-dlp` workflow for videos the user owns or is authorized to download.
- Persistent conversion and appearance preferences.
- Global Linux terminal launcher using `ASCII_WPP`.

## Technology

- Python 3.10+
- PySide6
- OpenCV
- NumPy
- Pillow
- FFmpeg
- `mpvpaper` on supported Linux Wayland desktops

---

## Quick start — Linux

### 1. Install system dependencies

On Arch Linux / BlackArch:

```bash
sudo pacman -S ffmpeg mpvpaper grim ttf-dejavu
```

### 2. Clone the repository

```bash
git clone https://github.com/Qaiaabi/ascii-converter.git
cd ascii-converter
```

### 3. Create the Python environment

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 4. Install the global terminal command

The launcher is located inside the project at `ascii/ASCII_WPP`.

```bash
mkdir -p ~/.local/bin

chmod +x ascii/ASCII_WPP

ln -sfn "$(pwd)/ascii/ASCII_WPP" \
"$HOME/.local/bin/ASCII_WPP"

grep -Fqx 'export PATH="$HOME/.local/bin:$PATH"' ~/.bashrc || \
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc

source ~/.bashrc
```

### 5. Launch ASCII Converter

You can now launch the application from any terminal:

```bash
ASCII_WPP
```

### Remove the terminal shortcut

If you want to remove the global terminal command:

```bash
rm -f ~/.local/bin/ASCII_WPP
```

> `grim` is optional and is only used by the desktop color-sampling feature. `mpvpaper` is required for live wallpaper.

---

## Quick start — Windows

### Requirements

- Python 3.10+
- FFmpeg
- Git

Make sure `ffmpeg.exe` is available on your system `PATH`.

### Installation

Clone the repository:

```powershell
git clone https://github.com/Qaiaabi/ascii-converter.git
cd ascii-converter
```

Create the Python environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Launch the application:

```powershell
.\run.ps1
```

> Windows GUI and video conversion can be tested in this alpha release. Windows live wallpaper is not implemented yet.

---

## Run tests

Install pytest:

```bash
python -m pip install pytest
```

Compile and test the project:

```bash
python -m compileall -q app.py core backends services src ui tests
python -m pytest -q
```

## Project structure

```text
ascii-converter/
├── ascii/
│   └── ASCII_WPP
├── assets/
├── backends/
├── config/
├── core/
├── input/
├── output/
├── packaging/
├── services/
├── src/
├── tests/
├── ui/
├── app.py
├── run.sh
├── run.ps1
├── requirements.txt
└── README.md
```

## Data and privacy

In a source checkout, input videos, converted output, and settings are stored under the project directory.

In a frozen build, writable application data is stored in the user's application-data location.

Do not commit personal videos, generated output, local settings, logs, or virtual environments.

The optional YouTube workflow uses `yt-dlp`. Only download content that you own or are authorized to download, and comply with the relevant website terms and applicable law.

## Contributing

Contributions, bug reports, and suggestions are welcome.

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines.

Bug reports should include:

- Application version
- Operating system
- Desktop environment
- Reproduction steps
- Relevant log output

Do not attach private media unnecessarily.

## Security

For security-related issues, please refer to [SECURITY.md](SECURITY.md).

## License

ASCII Converter is licensed under the [MIT License](LICENSE).

## Current release notes — 1.0.0-alpha.3

- Hardened conversion input validation and FFmpeg failure reporting.
- Conversion writes to a temporary output and only publishes the final file after successful encoding.
- Settings writes are atomic to reduce the risk of corrupting preferences after an interrupted write.
- Temporary YouTube downloads and desktop color samples use centralized application paths.
- Added MIT license, contribution guidance, security policy, issue templates, and CI workflow.
- Improved wallpaper process lifecycle and conversion cancellation.
- Windows live wallpaper remains unimplemented and must not be advertised as supported yet.

---

**Developed by Qaia Abiyasha**

[GitHub Repository](https://github.com/Qaiaabi/ascii-converter)