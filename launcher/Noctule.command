#!/bin/sh
# macOS : double-clic pour lancer le lanceur OSINT (python3 du venv créé par install.sh s'il existe)
cd "$(dirname "$0")" || exit 1
PY=python3
[ -x ../.venv/bin/python3 ] && PY=../.venv/bin/python3
exec "$PY" osint_launcher.py
