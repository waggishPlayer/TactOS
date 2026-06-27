#!/usr/bin/env bash
# Tacura startup launcher script
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
cd "$SCRIPT_DIR/src" || exit 1

export TACURA_MODE=learning
export PYTHONPATH="$SCRIPT_DIR/src:$PYTHONPATH"

if [ -f "$SCRIPT_DIR/venv/bin/python3" ]; then
    exec "$SCRIPT_DIR/venv/bin/python3" main.py
else
    exec python3 main.py
fi
