#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [[ ! -x ".venv/bin/python" ]]; then
    echo "Virtual environment belum ditemukan. Buat dengan: python -m venv .venv"
    exit 1
fi
exec .venv/bin/python app.py
