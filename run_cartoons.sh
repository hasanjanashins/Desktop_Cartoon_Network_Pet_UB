#!/usr/bin/env bash
set -eu

SCRIPT_DIR="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
APP="$SCRIPT_DIR/cartoon_pets.py"

if [[ "${1:-}" == "--install" ]]; then
    BIN_DIR="$HOME/.local/bin"
    mkdir -p "$BIN_DIR"
    chmod +x "$APP" "$0"
    for cmd in pets pets-stop doraemon shinchan hattori bheem keymon raju cartoon-pets; do
        ln -sfn "$APP" "$BIN_DIR/$cmd"
    done
    for name in doraemon shinchan ninjahattori chhotabheem keymonache mightyraju; do
        ln -sfn "$APP" "$BIN_DIR/cartoon-$name"
    done
    printf '[CartoonPets] Installed short commands into %s:\n' "$BIN_DIR"
    printf '  pets, pets-stop, doraemon, shinchan, hattori, bheem, keymon, raju\n'
    exit 0
fi

if [[ "$(uname -s)" == "Linux" && -n "${DISPLAY:-}" ]]; then
    export GDK_BACKEND=x11
fi

exec python3 "$APP" "$@"

