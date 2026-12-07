#!/bin/sh
# Lancé depuis le menu (sans terminal) : python3 du venv créé par install.sh s'il existe ; erreurs dans noctule.log
cd "$(dirname "$0")" || exit 1
PY=python3
[ -x ../.venv/bin/python3 ] && PY=../.venv/bin/python3
exec "$PY" osint_launcher.py 2>>noctule.log
