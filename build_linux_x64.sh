#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
bits="$(python3 -c 'import struct; print(struct.calcsize("P")*8)')"
if [[ "$bits" != "64" ]]; then
  echo "This script requires 64-bit Python on Linux." >&2
  exit 1
fi
python3 -c 'import tkinter' || { echo "Install python3-tk first (for example: sudo apt install python3-tk)." >&2; exit 1; }
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python build_app.py
