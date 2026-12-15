#!/usr/bin/env bash
# Remove the moncloak service, the GNOME shortcut, and any leak-guard state.
set -euo pipefail

here="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
python="${PYTHON:-/usr/bin/python3}"
if [ ! -x "$python" ]; then
  python="$(command -v python3)"
fi

# Stopping the service restores any gsettings the leak guard changed.
systemctl --user disable --now moncloak.service >/dev/null 2>&1 || true
# If the daemon died while veiled, restore from the saved state file.
"$python" "$here/moncloak.py" --restore || true
rm -f "$HOME/.config/systemd/user/moncloak.service"
systemctl --user daemon-reload
rmdir "${XDG_STATE_HOME:-$HOME/.local/state}/moncloak" 2>/dev/null || true

if command -v gsettings >/dev/null 2>&1 \
   && gsettings list-schemas | grep -qx org.gnome.settings-daemon.plugins.media-keys; then
  media=org.gnome.settings-daemon.plugins.media-keys
  item=/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/moncloak/

  "$python" - "$media" "$item" <<'PY'
import ast, subprocess, sys

media, item = sys.argv[1], sys.argv[2]
raw = subprocess.check_output(
    ["gsettings", "get", media, "custom-keybindings"], text=True
).strip()
current = [] if raw == "@as []" else list(ast.literal_eval(raw))
current = [p for p in current if p != item]
subprocess.check_call(
    ["gsettings", "set", media, "custom-keybindings", str(current)]
)
PY
  gsettings reset-recursively "${media}.custom-keybinding:${item}" || true
fi

echo "moncloak removed"
