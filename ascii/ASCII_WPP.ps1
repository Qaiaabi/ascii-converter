param()

$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $PSScriptRoot
$StateDir = Join-Path $env:LOCALAPPDATA "ASCII-WPP"
$LogFile = Join-Path $StateDir "app.log"

New-Item -ItemType Directory -Force -Path $StateDir | Out-Null

function Write-ProgressLine {
    param([string]$Label)

    Write-Host ("{0,-24} " -f $Label) -ForegroundColor White -NoNewline

    for ($i = 1; $i -le 16; $i++) {
        Write-Host "█" -ForegroundColor DarkRed -NoNewline
        Start-Sleep -Milliseconds 25
    }

    Write-Host " OK" -ForegroundColor Red
}

Clear-Host

Write-Host @"
     _    ____   ____  ___ ___
    / \  / ___| / ___||_ _|_ _|
   / _ \ \___ \| |     | | | |
  / ___ \ ___) | |___  | | | |
 /_/   \_\____/ \____||___|___|
"@ -ForegroundColor DarkRed

Write-Host "by Qaia Abiyasha & her best partner GPT" -ForegroundColor White
Write-Host "//still love H" -ForegroundColor Red
Write-Host "LIVE WALLPAPER STUDIO" -ForegroundColor DarkGray
Write-Host "VERSION 1.0.0-alpha.3" -ForegroundColor DarkGray
Write-Host ""

if (!(Test-Path "$ProjectDir\.ascii-converter-root") -or
    !(Test-Path "$ProjectDir\app.py")) {
    Write-Host "[ERROR] Project folder not found." -ForegroundColor Red
    exit 1
}

$Python = "$ProjectDir\.venv\Scripts\pythonw.exe"
if (!(Test-Path $Python)) {
    $Python = "$ProjectDir\.venv\Scripts\python.exe"
}

$App = "$ProjectDir\app.py"

if (!(Test-Path $Python) -or !(Test-Path $App)) {
    Write-Host "[ERROR] Python environment or app.py missing." -ForegroundColor Red
    exit 1
}

$Existing = Get-CimInstance Win32_Process |
    Where-Object {
        $_.Name -match '^pythonw?\.exe$' -and
        $_.CommandLine -like "*$App*"
    }

if ($Existing) {
    Write-Host "[!] ASCII Converter is already running." -ForegroundColor Red
    exit 0
}

Write-Host "INITIALIZING SYSTEM..." -ForegroundColor DarkGray
Write-Host ""

Write-ProgressLine "Loading interface"
Write-ProgressLine "Preparing engine"
Write-ProgressLine "Scanning workspace"
Write-ProgressLine "Initializing modules"

Write-Host ""
Write-Host ">> LAUNCHING ASCII CONVERTER" -ForegroundColor DarkRed

$Process = Start-Process `
    -FilePath $Python `
    -ArgumentList "`"$App`"" `
    -WorkingDirectory $ProjectDir `
    -RedirectStandardOutput $LogFile `
    -RedirectStandardError "$StateDir\error.log" `
    -PassThru

Start-Sleep -Milliseconds 700
$Process.Refresh()

if (!$Process.HasExited) {
    Write-Host ""
    Write-Host "[ SUCCESS ] " -ForegroundColor Red -NoNewline
    Write-Host "Application launched." -ForegroundColor White
    Write-Host "Background : ACTIVE" -ForegroundColor DarkGray
    Write-Host ""
}
else {
    Write-Host "[ ERROR ] Application exited." -ForegroundColor Red
    Write-Host "Check: $LogFile" -ForegroundColor DarkGray
    exit 1
}