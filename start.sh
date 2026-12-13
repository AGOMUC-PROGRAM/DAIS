#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"
if [ ! -x .venv/bin/python ]; then
    printf '%s\n' 'Run bash install.sh first.'
    exit 1
fi
if [ -z "${LLAMA_BIN:-}" ] && [ -x .dais/llama-server ]; then
    export LLAMA_BIN="$PWD/.dais/llama-server"
fi
exec .venv/bin/python -B app.py "$@"
