#!/usr/bin/env bash
# Install the veil daemon as a systemd user service and bind Ctrl+Alt+H (GNOME).
set -euo pipefail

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

# 3. GNOME Shell extension for true live blur. GNOME scans extension
#    directories only at login, so this takes effect on the next login.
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

key = ("org.gnome.shell", "enabled-extensions")
raw = subprocess.check_output(["gsettings", "get", *key], text=True).strip()
current = [] if raw == "@as []" else list(ast.literal_eval(raw))
if "screenveil@local" not in current:
    current.append("screenveil@local")
    subprocess.check_call(
        ["gsettings", "set", *key, str(current)]
    )
PY
  fi
  command -v gnome-extensions >/dev/null 2>&1 \
    && gnome-extensions enable screenveil@local >/dev/null 2>&1 || true
  echo "GNOME Shell extension installed; live blur activates at your next login."
fi

echo "veil.service enabled and started"
