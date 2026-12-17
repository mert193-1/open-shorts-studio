#!/bin/sh
# macOS / Linux setup; uses no administrator commands or automatic system changes.
set -eu
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"
if ! "$PYTHON" -c 'import sys;assert sys.version_info >= (3,10)' >/dev/null 2>&1; then
  echo "Install Python 3.10 or later, then run setup again." >&2; exit 1
fi
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
  echo "Install FFmpeg and FFprobe (full build with libx264, AAC, libass)." >&2; exit 1
fi
printf 'Create a local Python environment and install required packages? [y/N] '
read -r answer
case "$answer" in y|Y|yes|YES) ;; *) exit 0;; esac
"$PYTHON" -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
printf 'Install optional local speech and face engines? [y/N] '
read -r answer
case "$answer" in y|Y|yes|YES) .venv/bin/python -m pip install -r requirements-ai.txt || echo "Optional engines could not be installed. Core tools remain available.";; esac
.venv/bin/python app.py --check
echo "Setup complete. Run ./start_unix.sh to open Studio."
