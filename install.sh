#!/usr/bin/env bash
# Install the veil daemon as a systemd user service and bind Ctrl+Alt+H (GNOME).
# Default mode: opaque frosted overlay. Use --with-live-blur for the
# experimental GNOME Shell live-blur extension.
set -euo pipefail

with_live_blur=0
for arg in "$@"; do
  case "$arg" in
    --with-live-blur) with_live_blur=1 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

here="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
python="${PYTHON:-/usr/bin/python3}"
if [ ! -x "$python" ]; then
  python="$(command -v python3)"
fi
if ! "$python" -c "import gi" >/dev/null 2>&1; then
  echo "error: $python lacks PyGObject (install python3-gi or set PYTHON=)" >&2
  exit 1
fi

# 1. systemd user service
unit_dir="$HOME/.config/systemd/user"
mkdir -p "$unit_dir"
cat > "$unit_dir/veil.service" <<EOF
[Unit]
Description=ScreenVeil veil daemon
After=graphical-session.target

[Service]
ExecStart=$python $here/veil.py
Restart=on-failure

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now veil.service

# 2. GNOME custom shortcut. The binding schema type is a string, not an array.
if command -v gsettings >/dev/null 2>&1 \
   && gsettings list-schemas | grep -qx org.gnome.settings-daemon.plugins.media-keys; then
  media=org.gnome.settings-daemon.plugins.media-keys
  item=/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/screenveil/
  schema="${media}.custom-keybinding:${item}"

  gsettings set "$schema" name "ScreenVeil toggle"
  gsettings set "$schema" command "$here/veilctl toggle"
  gsettings set "$schema" binding "<Alt><Ctrl>h"

  python3 - "$media" "$item" <<'PY'
import ast, subprocess, sys

media, item = sys.argv[1], sys.argv[2]
raw = subprocess.check_output(
    ["gsettings", "get", media, "custom-keybindings"], text=True
).strip()
current = [] if raw == "@as []" else list(ast.literal_eval(raw))
current = [p for p in current if not p.endswith("/veil0/") and p != item]
current.append(item)
subprocess.check_call(
    ["gsettings", "set", media, "custom-keybindings", str(current)]
)
PY
  echo "GNOME shortcut Ctrl+Alt+H -> $here/veilctl toggle"
fi

# 3. Optional GNOME Shell extension (experimental live blur).
if [ "$with_live_blur" -eq 1 ]; then
  ext_src="$here/gnome-extension/screenveil@local"
  ext_dst="$HOME/.local/share/gnome-shell/extensions/screenveil@local"
  if [ -d "$ext_src" ]; then
    mkdir -p "$(dirname "$ext_dst")"
    rm -rf "$ext_dst"
    cp -r "$ext_src" "$ext_dst"
    if command -v gsettings >/dev/null 2>&1; then
      python3 - <<'PY'
import ast
import subprocess

uuid = "screenveil@local"

def load(key):
    raw = subprocess.check_output(["gsettings", "get", *key], text=True).strip()
    return [] if raw == "@as []" else list(ast.literal_eval(raw))

def save(key, value):
    subprocess.check_call(["gsettings", "set", *key, str(value)])

enabled_key = ("org.gnome.shell", "enabled-extensions")
enabled = load(enabled_key)
if uuid not in enabled:
    enabled.append(uuid)
    save(enabled_key, enabled)

disabled_key = ("org.gnome.shell", "disabled-extensions")
disabled = load(disabled_key)
if uuid in disabled:
    disabled.remove(uuid)
    save(disabled_key, disabled)
PY
    fi
    command -v gnome-extensions >/dev/null 2>&1 \
      && gnome-extensions enable screenveil@local >/dev/null 2>&1 || true
    echo "GNOME Shell extension installed; live blur activates at your next login."
  fi
else
  command -v gnome-extensions >/dev/null 2>&1 \
    && gnome-extensions disable screenveil@local >/dev/null 2>&1 || true
  if command -v gsettings >/dev/null 2>&1; then
    python3 - <<'PY'
import ast
import subprocess

key = ("org.gnome.shell", "enabled-extensions")
raw = subprocess.check_output(["gsettings", "get", *key], text=True).strip()
current = [] if raw == "@as []" else list(ast.literal_eval(raw))
if "screenveil@local" in current:
    current.remove("screenveil@local")
    subprocess.check_call(["gsettings", "set", *key, str(current)])
PY
  fi
  echo "Frosted overlay mode. Shell extension not enabled (use --with-live-blur for the experimental blur)."
fi

echo "veil.service enabled and started"
