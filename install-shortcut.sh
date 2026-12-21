#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$HOME/.local/bin"
mkdir -p "$BIN_DIR"
printf '%s\n' '1.0.0-alpha.3' > "$PROJECT_DIR/.ascii-converter-root"

cat > "$BIN_DIR/ASCII_WPP" <<EOF2
#!/usr/bin/env bash
set -euo pipefail

PREFERRED_PROJECT_DIR="$PROJECT_DIR"
STATE_DIR="\$HOME/.local/state/ascii-wpp"
LOG_FILE="\$STATE_DIR/app.log"
CRIMSON='\033[38;5;160m'
RED='\033[38;5;203m'
WHITE='\033[1;37m'
DIM='\033[38;5;245m'
RESET='\033[0m'

mkdir -p "\$STATE_DIR"

PROJECT_DIR="\$PREFERRED_PROJECT_DIR"
if [[ ! -f "\$PROJECT_DIR/.ascii-converter-root" || ! -f "\$PROJECT_DIR/app.py" ]]; then
    PROJECT_DIR=""
    while IFS= read -r marker; do
        candidate="\$(dirname "\$marker")"
        if [[ -f "\$candidate/app.py" && -f "\$candidate/core/converter.py" ]]; then
            PROJECT_DIR="\$candidate"
            break
        fi
    done < <(find "\$HOME" -type f -name '.ascii-converter-root' -not -path '*/.cache/*' -print 2>/dev/null)
fi

clear
printf "\$CRIMSON"
cat <<'ART'
     _    ____   ____   ____ ___ ___
    / \\  / ___| / ___| / ___|_ _|_ _|
   / _ \\ \\___ \\| |     \\___ \\| | | |
  / ___ \\ ___) | |___   ___) | | | |
 /_/   \\_\\____/ \\____| |____/___|___|
ART
printf "\$RESET\n"
printf "\$WHITE       by Qaia Abiyasha & her best partner GPT\$RESET\n"
printf "\$CRIMSON                    //still love H\$RESET\n"
printf "\$DIM          LIVE WALLPAPER STUDIO\$RESET\n"
printf "\$DIM          VERSION 1.0.0-alpha.3\$RESET\n\n"

if [[ -z "\$PROJECT_DIR" ]]; then
    printf "\$RED[ERROR] Project folder not found.\$RESET\n"
    exit 1
fi

PYTHON="\$PROJECT_DIR/.venv/bin/python"
APP="\$PROJECT_DIR/app.py"
if [[ ! -x "\$PYTHON" || ! -f "\$APP" ]]; then
    printf "\$RED[ERROR] Python environment or app.py missing.\$RESET\n"
    printf "\$DIM Create the environment and install requirements first.\$RESET\n"
    exit 1
fi

if pgrep -u "\$USER" -f "\$PROJECT_DIR/app.py" >/dev/null; then
    printf "\$RED[!] ASCII Converter is already running.\$RESET\n"
    exit 0
fi

progress() {
    local label="\$1"
    printf "\$WHITE%-24s\$RESET " "\$label"
    for i in {1..16}; do
        printf "\$CRIMSON█\$RESET"
        sleep 0.025
    done
    printf " \$RED OK\$RESET\n"
}

printf "\$DIM INITIALIZING SYSTEM...\$RESET\n\n"
progress 'Loading interface'
progress 'Preparing engine'
progress 'Scanning workspace'
progress 'Initializing modules'
printf "\n\$CRIMSON>> LAUNCHING ASCII CONVERTER\$RESET\n"
nohup "\$PYTHON" "\$APP" >> "\$LOG_FILE" 2>&1 </dev/null &
APP_PID=\$!
disown "\$APP_PID" 2>/dev/null || true
sleep 0.5
if kill -0 "\$APP_PID" 2>/dev/null; then
    printf "\n\$RED[ SUCCESS ]\$RESET \$WHITE Application launched.\$RESET\n"
    printf "\$DIM Background : ACTIVE\$RESET\n\n"
else
    printf "\n\$RED[ ERROR ] Application exited. Check: \$LOG_FILE\$RESET\n"
    exit 1
fi
EOF2

chmod +x "$BIN_DIR/ASCII_WPP"
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    PROFILE="$HOME/.bashrc"
    touch "$PROFILE"
    grep -Fqx 'export PATH="$HOME/.local/bin:$PATH"' "$PROFILE" || \
        printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$PROFILE"
fi

echo "ASCII_WPP installed in $BIN_DIR"
echo "Run: source ~/.bashrc && ASCII_WPP"
