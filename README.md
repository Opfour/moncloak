# screenveil-linux

A privacy curtain for your Linux screen. One shortcut, and every monitor goes dark until you press it again. Nothing is closed, nothing is lost.

Inspired by [ScreenVeil](https://github.com/SalmaGz/ScreenVeil-Download) (Windows, closed source). This is a clean-room reimplementation for Linux: no code from the original, same idea.

## Status: minimal sketch

The veil is currently **opaque black**, not a frosted blur. That is deliberate: on Wayland, apps cannot blur what is behind them (blurring is the compositor's job), so the honest minimal version is a solid curtain. Real blur lands in the roadmap per-compositor.

## What it does today

- One shortcut, **Ctrl+Alt+H**, raises an opaque curtain over every monitor; the same shortcut lowers it. On this machine it is registered as a GNOME custom shortcut (`dconf`, `veil0`) pointing at `veilctl toggle`.
- **Escape** or a mouse click also lifts the curtain.
- `veilctl status / veil / unveil / toggle / quit` for scripting.
- 100% offline. No network, no accounts, no telemetry, no special permissions.

## What it does not do (yet)

- Frosted-glass blur (see Roadmap)
- Disguise mode (show your wallpaper instead)
- Covering only part of the screen
- Auto-veil when you step away (idle detection)
- Tray icon, themes, config file
- Blocking Alt+Tab / Win+Tab while veiled. Those keys belong to the compositor on Linux; no app can suppress them on Wayland. This feature is Windows-only and stays that way.

## What it takes to run

- Linux on X11 or Wayland.
- Python 3 with PyGObject and GTK 3. On Ubuntu/Debian: `sudo apt install python3-gi`.
  Note: use an interpreter that has `gi`. On this machine that is `/usr/bin/python3`; the default `python3` (pyenv) does not.
- Nothing else. No display server extensions, no root.

## Run it

```sh
# start the daemon (starts hidden, stays in the foreground)
/usr/bin/python3 veil.py &

# raise / lower the curtain
./veilctl toggle
./veilctl status
```

Bind the shortcut in your desktop settings so it works from anywhere:

- GNOME: Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts → set keys to Ctrl+Alt+H, command to `/home/david/screenveil-linux/veilctl toggle` (use the absolute path).
- KDE: System Settings → Shortcuts → Add New → Custom Shortcuts.

Optional, keep it alive across logins (`~/.config/systemd/user/veil.service`):

```ini
[Unit]
Description=ScreenVeil veil daemon

[Service]
ExecStart=/usr/bin/python3 /home/david/screenveil-linux/veil.py
Restart=on-failure

[Install]
WantedBy=default.target
```

Then `systemctl --user enable --now veil`.

## Tests

```sh
pytest tests/
```

The current tests cover `veilctl`'s protocol behavior without needing a display. The daemon itself is verified by hand on a live session.

## Roadmap

1. Real blur where the compositor allows it: KWin window rules on KDE, picom blur tags on X11. Opaque fallback elsewhere.
2. Disguise mode (render your own wallpaper image behind the curtain).
3. Partial covers (pin a box over one app, remove only by shortcut).
4. Auto-veil on idle via logind `IdleHint` / D-Bus.
5. Tray icon, themes, config file, packaging.

## Known limitations

- Wayland decides where windows go, so covering every monitor from every monitor is best-effort; on X11 it is exact.
- While veiled, your screensaver/lock still works normally. The veil is not a lock; use Win+L equivalent (Super+L) to actually lock.

## License

AGPL-3.0. See [LICENSE](LICENSE). Not affiliated with the original ScreenVeil or its author.
