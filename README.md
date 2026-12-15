# screenveil-linux

A privacy curtain for your Linux screen. One shortcut, and every monitor melts into a blur until you press it again. Nothing is closed, nothing is lost.

Inspired by [ScreenVeil](https://github.com/SalmaGz/ScreenVeil-Download) (Windows, closed source). This is a clean-room reimplementation for Linux: no code from the original, same idea.

## Status: minimal sketch

On GNOME, a bundled Shell extension puts a **live blurred clone** of your real windows over the screen. That is the true blur. The extension is loaded at login time, so it activates after one logout and login; until then, and on desktops without the extension, the daemon falls back to a frosted-glass overlay built from your wallpaper (heavily blurred, darkened, tinted). `VEIL_LOOK=black` gives the plain black curtain.

## What it does today

- One shortcut, **Ctrl+Alt+H**, raises the curtain over every monitor; the same shortcut lowers it. `install.sh` registers it as a GNOME custom shortcut pointing at `veilctl toggle`.
- **Escape** or a mouse click also lifts the curtain, in both the Shell extension and the daemon's own window mode.
- True live blur of your real windows when the bundled GNOME Shell extension is active. Without it, a frosted wallpaper look; `VEIL_LOOK=black` gives the plain black curtain.
- `veilctl status / veil / unveil / toggle / quit` for scripting.
- 100% offline. No network, no accounts, no telemetry, no special permissions.

## What it does not do (yet)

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

### True blur on GNOME

`install.sh` also installs the bundled Shell extension `gnome-extension/screenveil@local` and adds it to `org.gnome.shell enabled-extensions`. GNOME scans extension directories only at login, so the live blur starts working after one logout and login. Until then the daemon falls back to the frosted wallpaper.

The extension exports `org.screenveil.Veil` over D-Bus; the daemon calls `Show`/`Hide` there when it is present. If the extension is disabled or absent, the daemon shows its own frost windows.

Blur strength is a resolution divisor, not a percentage: `8` renders the clone at one eighth of screen resolution. Change it live (1 is mild, 16 is maximum fog) and it is remembered in `~/.config/screenveil/blur`:

```sh
gdbus call --session --dest org.screenveil.Veil --object-path /org/screenveil/Veil --method org.screenveil.Veil.SetBlur 8
```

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

1. Compositor blur elsewhere: KWin window rules on KDE, picom blur tags on X11.
2. Disguise mode (render your own wallpaper image behind the curtain).
3. Partial covers (pin a box over one app, remove only by shortcut).
4. Auto-veil on idle via logind `IdleHint` / D-Bus.
5. Tray icon, themes, config file, packaging.

## Known limitations

- Wayland decides where windows go, so covering every monitor from every monitor is best-effort; on X11 it is exact.
- While veiled, your screensaver/lock still works normally. The veil is not a lock; use Win+L equivalent (Super+L) to actually lock.

## License

AGPL-3.0. See [LICENSE](LICENSE). Not affiliated with the original ScreenVeil or its author.
