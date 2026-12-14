#!/usr/bin/env bash
set -eu

SCRIPT_DIR="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
APP="$SCRIPT_DIR/cartoon_pets.py"
BIN_DIR="$HOME/.local/bin"

SHORT_CMDS=(pets pets-stop doraemon shinchan hattori bheem keymon raju cartoon-pets)
LONG_CMDS=(
    cartoon-doraemon
    cartoon-shinchan
    cartoon-ninjahattori
    cartoon-chhotabheem
    cartoon-keymonache
    cartoon-mightyraju
)

ensure_path_in_rc() {
    local rc_file="$1"
    [[ -f "$rc_file" ]] || return 0
    if grep -q 'CartoonPets PATH setup' "$rc_file" 2>/dev/null; then
        return 0
    fi
    cat >> "$rc_file" <<'EOF'

# >>> CartoonPets PATH setup >>>
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) export PATH="$HOME/.local/bin:$PATH" ;;
esac
# <<< CartoonPets PATH setup <<<
EOF
}

check_linux_deps() {
    if ! /usr/bin/python3 -c "
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gtk, Gdk, GdkPixbuf
import cairo
from PIL import Image
" >/dev/null 2>&1; then
        if command -v apt-get >/dev/null 2>&1; then
            printf '[CartoonPets] Installing required Linux GTK3 + Pillow packages via apt...\n'
            sudo apt-get update
            sudo apt-get install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 python3-pil x11-xserver-utils
        else
            printf '[CartoonPets] ERROR: Missing GTK3/PyGObject/Cairo/Pillow Python packages.\n' >&2
            printf 'Install python3-gobject, gtk3, gdk-pixbuf2, pycairo, and python3-pillow first.\n' >&2
            exit 1
        fi
    fi
}

case "${1:-}" in
    --install)
        if [[ "$(uname -s)" == "Linux" ]]; then
            check_linux_deps
        fi
        mkdir -p "$BIN_DIR"
        chmod +x "$APP" "$0"
        for cmd in "${SHORT_CMDS[@]}" "${LONG_CMDS[@]}"; do
            ln -sfn "$APP" "$BIN_DIR/$cmd"
        done
        ensure_path_in_rc "$HOME/.bashrc"
        ensure_path_in_rc "$HOME/.profile"
        ensure_path_in_rc "$HOME/.zshrc"
        printf '[CartoonPets] Installed commands into %s:\n' "$BIN_DIR"
        printf '  All 6 + Control Panel : pets\n'
        printf '  Single buddies        : doraemon, shinchan, hattori, bheem, keymon, raju\n'
        printf '  Stop running pets     : pets-stop\n'
        printf '\nIf this is your first install, run: source ~/.bashrc\n'
        exit 0
        ;;
    --uninstall)
        "$APP" --stop >/dev/null 2>&1 || true
        for cmd in "${SHORT_CMDS[@]}" "${LONG_CMDS[@]}"; do
            rm -f "$BIN_DIR/$cmd"
        done
        printf '[CartoonPets] Removed installed commands from %s.\n' "$BIN_DIR"
        exit 0
        ;;
    -h|--help)
        cat <<'EOF'
Usage: ./run_cartoons.sh [--install | --uninstall | CARTOON_PETS_ARGS...]

Options:
  --install     Check Linux GTK3/Pillow dependencies and install short commands
                (pets, pets-stop, doraemon, shinchan, hattori, bheem, keymon, raju)
                into ~/.local/bin
  --uninstall   Stop running Cartoon Pets and remove installed commands
  --help        Show this help message
EOF
        exit 0
        ;;
esac

if [[ "$(uname -s)" == "Linux" && -n "${DISPLAY:-}" ]]; then
    export GDK_BACKEND=x11
fi

exec python3 "$APP" "$@"
