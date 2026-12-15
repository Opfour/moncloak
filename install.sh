#!/usr/bin/env bash
# Install the moncloak daemon as a systemd user service and bind Ctrl+Alt+H
# (GNOME). The curtain is an opaque frosted-glass overlay.
set -euo pipefail

here="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
python="${PYTHON:-/usr/bin/python3}"
if [ ! -x "$python" ]; then
  python="$(command -v python3)"
fi
# These break the systemd unit (% and $ expand inside quotes) or the shortcut.
case "$here$python" in
  *[\'\"\\%\$]*)
    echo "error: install path must not contain ' \" \\ % or \$: $here $python" >&2
    exit 1
    ;;
esac
if ! "$python" -c "import gi" >/dev/null 2>&1; then
  echo "error: $python lacks PyGObject (install python3-gi or set PYTHON=)" >&2
  exit 1
fi

# 0. Legacy: this project was called screenveil. Remove the old unit.
legacy_unit="$HOME/.config/systemd/user/veil.service"
if [ -f "$legacy_unit" ]; then
  systemctl --user disable --now veil.service >/dev/null 2>&1 || true
  rm -f "$legacy_unit"
fi

# 1. systemd user service
unit_dir="$HOME/.config/systemd/user"
mkdir -p "$unit_dir"
cat > "$unit_dir/moncloak.service" <<EOF
[Unit]
Description=moncloak daemon
After=graphical-session.target
PartOf=graphical-session.target

[Service]
ExecStart="$python" "$here/moncloak.py"
Restart=on-failure
RestartSec=2

[Install]
WantedBy=graphical-session.target
EOF
systemctl --user daemon-reload
systemctl --user enable moncloak.service
systemctl --user restart moncloak.service

# 2. GNOME custom shortcut. The binding schema type is a string, not an array.
if command -v gsettings >/dev/null 2>&1 \
   && gsettings list-schemas | grep -qx org.gnome.settings-daemon.plugins.media-keys; then
  media=org.gnome.settings-daemon.plugins.media-keys
  base=/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings
  item="$base/moncloak/"
  schema="${media}.custom-keybinding:${item}"
  gsettings reset-recursively "${media}.custom-keybinding:$base/screenveil/" || true

  gsettings set "$schema" name "moncloak toggle"
  gsettings set "$schema" command "\"'$here/moncloakctl' toggle\""
  gsettings set "$schema" binding "<Alt><Ctrl>h"

  python3 - "$media" "$item" <<'PY'
import ast, subprocess, sys

media, item = sys.argv[1], sys.argv[2]
raw = subprocess.check_output(
    ["gsettings", "get", media, "custom-keybindings"], text=True
).strip()
current = [] if raw == "@as []" else list(ast.literal_eval(raw))
legacy = ("/veil0/", "/screenveil/")
current = [p for p in current if not p.endswith(legacy) and p != item]
current.append(item)
subprocess.check_call(
    ["gsettings", "set", media, "custom-keybindings", str(current)]
)
PY
  echo "GNOME shortcut Ctrl+Alt+H -> $here/moncloakctl toggle"
fi

echo "moncloak.service enabled and started"
