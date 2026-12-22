# ASCII Converter --- Windows Installation Guide

This guide explains how to install and run **ASCII Converter** on
Windows 10 or Windows 11 (64-bit), including the Windows multi-monitor
live wallpaper feature.

Follow the steps in order. You do not need to create the virtual
environment manually in advance or modify the application source code.

## 1. System requirements

Before starting, make sure you have:

-   Windows 10 or Windows 11 (64-bit).
-   Python 3.10 or newer (64-bit).
-   Git for Windows.
-   FFmpeg.
-   7-Zip (to extract the MPV archive).
-   MPV (required for live wallpaper).

### Download links

  Software          Download
  ----------------- ---------------------------------------------
  Python            <https://www.python.org/downloads/windows/>
  Git for Windows   <https://git-scm.com/downloads/win>
  7-Zip             <https://www.7-zip.org/>
  FFmpeg builds     <https://www.gyan.dev/ffmpeg/builds/>

During Python installation, enable **Add Python to PATH** if the
installer offers that option.

After installing Python and Git, open a **new PowerShell window** and
verify:

``` powershell
py --version
git --version
```

Python 3.10 or newer should be reported, and Git should display its
version.

## 2. Install FFmpeg

First, check whether Windows Package Manager (`winget`) is available:

``` powershell
winget --version
```

If the command displays a version, install FFmpeg with:

``` powershell
winget install --id Gyan.FFmpeg.Shared -e
```

If `winget` is not available, download an FFmpeg Windows build from:

<https://www.gyan.dev/ffmpeg/builds/>

Follow the instructions provided by the FFmpeg distributor to install it
and add its `bin` directory to your Windows `PATH`.

After installation, close PowerShell, open a new PowerShell window, and
verify:

``` powershell
ffmpeg -version
```

If FFmpeg version information appears, it is available in the terminal.

## 3. Download and install MPV

MPV is required by the Windows live wallpaper backend. It is not
required just to open the converter, but live wallpaper will not work
without it.

Download this 64-bit MPV build:

**[Download
mpv-x86_64-20261221-git-af4a2cd749.7z](https://github.com/zhongfly/mpv-winbuild/releases/download/2026-12-21-af4a2cd749/mpv-x86_64-20261221-git-af4a2cd749.7z)**

This is the standard `x86_64` build, not the CPU-specific `x86_64-v3`
build.

### Extract MPV

1.  Install 7-Zip if it is not already installed.
2.  Right-click the downloaded `.7z` archive.
3.  Choose **7-Zip → Extract to...**.
4.  Open the extracted folder.
5.  Create the destination folder:

``` powershell
New-Item -ItemType Directory -Force -Path "C:\Apps\mpv"
```

6.  Copy the **contents** of the extracted MPV folder into
    `C:\Apps\mpv\`. Copy the files and folders inside it, including
    `mpv.exe`; do not copy only the outer folder.
7.  Confirm that the executable is located at exactly:

``` text
C:\Apps\mpv\mpv.exe
```

Do not leave `mpv.exe` inside an extra nested directory.

### Verify MPV

Run:

``` powershell
Test-Path "C:\Apps\mpv\mpv.exe"
```

The expected result is:

``` text
True
```

Then check that MPV can start:

``` powershell
& "C:\Apps\mpv\mpv.exe" --version
```

MPV version information should appear.

The application checks for MPV in the system `PATH` first. If it is not
found there, it checks the fallback location:

``` text
C:\Apps\mpv\mpv.exe
```

## 4. Download the project

Open PowerShell and go to the folder where you want to keep the project.
For example:

``` powershell
New-Item -ItemType Directory -Force -Path "$HOME\Projects"
Set-Location "$HOME\Projects"
```

Clone the repository:

``` powershell
git clone https://github.com/Qaiaabi/ascii-converter.git
```

Enter the project directory:

``` powershell
Set-Location .\ascii-converter
```

You should now be in the project folder:

``` text
C:\Users\<your-user>\Projects\ascii-converter
```

The exact path may differ depending on your Windows account and where
you cloned the repository.

## 5. Create the Python virtual environment

From the project directory, create the virtual environment:

``` powershell
py -m venv .venv
```

Upgrade pip using the Python executable inside that environment:

``` powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

This keeps the project's Python packages separate from other Python
installations on your computer.

## 6. Install Python dependencies

Install the packages listed by the project:

``` powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Wait for the command to finish. Do not continue if pip reports that the
installation failed. If it fails, read the error message and see the
troubleshooting section below.

The project dependencies include packages such as:

-   PySide6
-   OpenCV
-   NumPy
-   Pillow
-   yt-dlp

You do not need to install these packages individually when the
`requirements.txt` installation completes successfully.

## 7. Run ASCII Converter

Make sure PowerShell is still in the `ascii-converter` project
directory.

Start the application with:

``` powershell
.\run.ps1
```

### If PowerShell blocks the script

If PowerShell reports that script execution is disabled, allow scripts
for the current PowerShell process only:

``` powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then run the launcher again:

``` powershell
.\run.ps1
```

This process-scoped setting applies only to the current PowerShell
window. It does not permanently change the machine-wide execution
policy.

## 8. Set a video as Windows live wallpaper

To use the Windows live wallpaper feature:

1.  Open ASCII Converter.
2.  Go to the wallpaper section.
3.  Select a converted video or another supported video file.
4.  Apply the video as the wallpaper.
5.  Allow the wallpaper service to start when prompted or when the
    application starts it.

The Windows backend uses MPV and supports rendering wallpaper across
connected monitors. The wallpaper service is designed to keep the
wallpaper running when the main application window is closed.

**Important:** MPV must be installed and discoverable at either a
location in the system `PATH` or the fallback path
`C:\Apps\mpv\mpv.exe`.

## 9. Troubleshooting

### `py` is not recognized

Python or the Python Launcher may not be installed correctly, or may not
be available in `PATH`.

-   Re-run the Python installer.
-   Ensure the Python Launcher is installed.
-   Open a new PowerShell window.
-   Check again:

``` powershell
py --version
```

### `git` is not recognized

Install Git for Windows, then close and reopen PowerShell:

<https://git-scm.com/downloads/win>

Verify:

``` powershell
git --version
```

### `ffmpeg` is not recognized

Open a new PowerShell window after installing FFmpeg. If the command is
still unavailable, check that the FFmpeg `bin` directory was added to
the Windows `PATH`.

Verify:

``` powershell
ffmpeg -version
```

### MPV was not found

Check that this file exists:

``` text
C:\Apps\mpv\mpv.exe
```

Run:

``` powershell
Test-Path "C:\Apps\mpv\mpv.exe"
```

If the result is `False`, extract the MPV archive again and copy the
contents of the extracted folder directly into `C:\Apps\mpv\`.

### Python dependencies are missing

From the project directory, run:

``` powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Wait for pip to finish successfully, then launch the application again.

### `run.ps1` cannot be executed

In the same PowerShell window, run:

``` powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then:

``` powershell
.\run.ps1
```

### Wallpaper service did not start

First verify that MPV can run:

``` powershell
& "C:\Apps\mpv\mpv.exe" --version
```

Then check the application data directory:

``` powershell
explorer "$env:APPDATA\ASCII Converter"
```

If a service log is present, inspect it for the relevant error. You can
also check whether the wallpaper service is listening on its local
service port:

``` powershell
Get-NetTCPConnection -LocalPort 47631 -State Listen -ErrorAction SilentlyContinue
```

If no result appears, the service may not be running. Restart ASCII
Converter and try applying the wallpaper again.

------------------------------------------------------------------------

## Installation complete

ASCII Converter is ready to use on Windows.

For issues, bug reports, or feature requests, visit the project
repository:

<https://github.com/Qaiaabi/ascii-converter>
