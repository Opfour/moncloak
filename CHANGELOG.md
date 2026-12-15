# Changelog

## 1.0.0

First release. Renamed from screenveil-linux to moncloak.

- Renamed: `moncloak.py`, `moncloakctl`, `moncloak.service`, `MONCLOAK_*`
  environment variables, `$XDG_RUNTIME_DIR/moncloak/moncloak.sock`.
  `install.sh` removes the old `veil.service` and `screenveil` shortcut.
- GNOME leak guard: banners, Super overview, Alt+Tab and hot corners are off
  while veiled, restored on unveil, quit, next start, or `--restore`. Saved
  originals live in `~/.local/state/moncloak/` so a reboot cannot lose them.
- Click no longer dismisses the veil; Escape, the shortcut or `moncloakctl`
  do. Optional `MONCLOAK_MAX_SECONDS` failsafe lifts it automatically.
- Windows are rebuilt on monitor hotplug without ever uncovering the screen.
- Single-instance check; a hung daemon keeps its socket.
- Missing GNOME schema no longer crashes the daemon (non-GNOME desktops).
- No display: the daemon exits 1 and systemd retries.
- `moncloakctl` exits 2 on an unknown command; `moncloak.py --version`,
  `--restore`.
- `install.sh` quotes paths, rejects unsafe ones, restarts on re-run;
  `uninstall.sh` added.
- flake8, black and pyrefly clean; CI workflow added.

Not tested: multi-monitor hardware, X11, KDE, wlroots compositors.
Tested: Ubuntu, GNOME Shell 50, Wayland, single monitor.
