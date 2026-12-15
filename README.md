# screenveil-linux

A privacy curtain for your Linux screen. One shortcut, and every monitor goes dark until you press it again. Nothing is closed, nothing is lost.

Inspired by [ScreenVeil](https://github.com/SalmaGz/ScreenVeil-Download) (Windows, closed source). This is a clean-room reimplementation for Linux: no code from the original, same idea.

## Status: minimal sketch

The curtain is a **frosted-glass overlay** built from your desktop wallpaper: heavily blurred, darkened, and tinted. It is not a live blur of your windows, because on GNOME/Wayland an ordinary app cannot blur what is behind it (blurring is the compositor's job). The frost hides everything either way; it just looks like frosted glass instead of a black screen. `VEIL_LOOK=black` gives the plain black curtain back.

## What it does today

- One shortcut, **Ctrl+Alt+H**, raises the curtain over every monitor; the same shortcut lowers it. `install.sh` registers it as a GNOME custom shortcut pointing at `veilctl toggle`.
- **Escape** or a mouse click also lifts the curtain.
- Frosted look by default (`VEIL_LOOK=black` for the old black curtain).
- `veilctl status / veil / unveil / toggle / quit` for scripting.
- 100% offline. No network, no accounts, no telemetry, no special permissions.

## What it does not do (yet)

- Live blur of the actual screen content. That needs the compositor; on GNOME it would take a small Shell extension (snapshot + blur) rather than this app. See Roadmap.
- Disguise mode (show your wallpaper instead)
- Covering only part of the screen
- Auto-veil when you step away (idle detection)
- Tray icon, themes, config file
- Blocking Alt+Tab / Win+Tab while veiled. Those keys belong to the compositor on Linux; no app can suppress them on Wayland. This feature is Windows-only and stays that way.

## What it takes to run

- Linux on X11 or Wayland.
- Python 3 with PyGObject and GTK 3. On Ubuntu/Debian: `sudo apt install python3-gi`.
  Note: use an interpreter that has `gi`. On this machine that is `/usr/bin/python3`; the default `python3` (pyenv) does not.
- Pillow for the frosted look: `sudo apt install python3-pil`. Without it the curtain falls back to black.
- Nothing else. No display server extensions, no root.

## Run it

```sh
./install.sh
```

`install.sh` installs and starts the `veil.service` systemd user unit (so the daemon survives logins) and registers the GNOME custom shortcut **Ctrl+Alt+H** -> `veilctl toggle`.

Toggle manually with `./veilctl toggle` and check state with `./veilctl status`.

For the plain black curtain instead of frost, add `Environment=VEIL_LOOK=black` to the `[Service]` section of `~/.config/systemd/user/veil.service`, then `systemctl --user daemon-reload && systemctl --user restart veil`.

On KDE, add the shortcut in System Settings -> Shortcuts -> Custom Shortcuts with command `veilctl toggle` and binding Ctrl+Alt+H.

For a one-off run without installing:

```sh
/usr/bin/python3 veil.py &
./veilctl toggle
```

## Tests

```sh
pytest tests/
```

The current tests cover `veilctl`'s protocol behavior without needing a display. The daemon itself is verified by hand on a live session.

## Roadmap

1. Live blur of actual screen content: a small GNOME Shell extension that snapshots and blurs the real screen; KWin window rules on KDE; picom blur tags on X11.
2. Disguise mode (render your own wallpaper image behind the curtain).
3. Partial covers (pin a box over one app, remove only by shortcut).
4. Auto-veil on idle via logind `IdleHint` / D-Bus.
5. Tray icon, themes, config file, packaging.

## Known limitations

- Wayland decides where windows go, so covering every monitor from every monitor is best-effort; on X11 it is exact.
- While veiled, your screensaver/lock still works normally. The veil is not a lock; use Win+L equivalent (Super+L) to actually lock.

## License

AGPL-3.0. See [LICENSE](LICENSE). Not affiliated with the original ScreenVeil or its author.
