# screenveil-linux

A privacy curtain for your Linux screen. One shortcut, and every monitor turns into frosted glass until you press it again. Nothing is closed, nothing is lost.

Inspired by [ScreenVeil](https://github.com/SalmaGz/ScreenVeil-Download) (Windows, closed source). This is a clean-room reimplementation for Linux: no code from the original, same idea.

## Status: working, frosted overlay

The curtain is an opaque frosted-glass overlay built from your desktop wallpaper: heavily blurred, grained, darkened, and tinted. It hides everything because it is opaque. There is no screen content underneath to read, and it needs no screenshots, compositor hooks, or permissions.

A live window-blur version was tried and removed: Mutter's ClutterBlurEffect is a fixed 3x3 kernel and could not reach privacy-grade blur on a high-resolution display. Snapshot blur is next on the roadmap.

## What it does today

- One shortcut, **Ctrl+Alt+H**, raises the curtain over every monitor; the same shortcut lowers it. `install.sh` registers it as a GNOME custom shortcut pointing at `veilctl toggle`.
- **Escape** also lifts it. A mouse click does not (a bumped touchpad corner used to drop the veil).
- Opaque frosted overlay generated from the dark or light wallpaper, whichever has more structure, with a separate frost per monitor so mixed resolutions are not stretched. It refreshes automatically when the GNOME wallpaper changes. `VEIL_LOOK=black` gives the plain black curtain; `VEIL_LOOK=neutral` gives a generated gray frost that never uses your wallpaper.
- `veilctl status / veil / unveil / toggle / quit` for scripting.
- Control socket lives in `$XDG_RUNTIME_DIR/screenveil/veil.sock` with an owner-only directory and socket, and the daemon rejects connections from other users.
- Optional auto-veil: set `VEIL_IDLE_SECONDS=300` in the unit environment and the curtain raises itself after that many seconds with no keyboard or mouse input, then lifts when input returns. Off by default, GNOME only.
- GNOME leak guard: while veiled, notification banners, the Super overview key, Alt+Tab (`switch-applications` / `switch-windows`) and hot corners are switched off through gsettings, and restored on unveil, quit, or the next start if the daemon died while veiled. Set `VEIL_LOCKDOWN=0` to disable.
- 100% offline. No network, no accounts, no telemetry, no special permissions.

## What it does not do (yet)

- Live blur of actual screen content. Snapshot blur is the planned version.
- Disguise mode (show a clean wallpaper instead of a frosted one).
- Covering only part of the screen.
- Tray icon, themes, config file.
- Blocking Alt+Tab / Win+Tab while veiled. Those keys belong to the compositor on Linux; no app can suppress them on Wayland. This feature is Windows-only and stays that way.

## What it takes to run

- Linux on X11 or Wayland.
- Python 3 with PyGObject and GTK 3. On Ubuntu/Debian: `sudo apt install python3-gi`.
  Note: use an interpreter that has `gi`. On this machine that is `/usr/bin/python3`; the default `python3` (pyenv) does not.
- Pillow for the frosted overlay: `sudo apt install python3-pil`. Without it the curtain falls back to black.
- Nothing else. No display server extensions, no root.

## Run it

```sh
./install.sh
```

This installs and starts the `veil.service` systemd user unit (so the daemon survives logins) and registers the GNOME shortcut **Ctrl+Alt+H** -> `veilctl toggle`.

Toggle manually with `./veilctl toggle` and check state with `./veilctl status`.

Looks: `frost` (default, blurred wallpaper), `black`, or `neutral` (generated gray frost, no wallpaper). Set it with `Environment=VEIL_LOOK=neutral` in the `[Service]` section of `~/.config/systemd/user/veil.service`, then `systemctl --user daemon-reload && systemctl --user restart veil`.

Auto-veil: add `Environment=VEIL_IDLE_SECONDS=300` to `[Service]`, then daemon-reload and restart. The daemon polls Mutter's IdleMonitor and lifts the curtain automatically when input returns. If IdleMonitor is unavailable it logs that auto-veil is off.

On KDE, add the shortcut in System Settings -> Shortcuts -> Custom Shortcuts with command `veilctl toggle` and binding Ctrl+Alt+H.

## Controls

- Raise or lower: **Ctrl+Alt+H**
- Dismiss while veiled: **Escape** or Ctrl+Alt+H again
- Status: `./veilctl status`
- Manual: `./veilctl toggle`, `./veilctl veil`, `./veilctl unveil`

For a one-off run without installing:

```sh
/usr/bin/python3 veil.py &
./veilctl toggle
```

## Tests

```sh
pytest tests/
```

The tests cover `veilctl`'s protocol behavior and the helper logic (socket path, idle env parsing, neutral frost) without needing a display. The daemon itself is verified by hand on a live session.

## Roadmap

1. Snapshot blur: capture one still of the real screen, downsample it hard, and display it full screen. Static but guaranteed unreadable, with the real screen as the base.
2. Compositor blur elsewhere: KWin window rules on KDE, picom blur tags on X11.
3. Disguise mode (clean wallpaper image behind the curtain).
4. Partial covers (pin a box over one app, remove only by shortcut).
5. Tray icon, themes, config file, packaging.

## Known limitations

- Wayland decides where windows go, so covering every monitor from every monitor is best-effort; on X11 it is exact.
- While veiled, your screensaver/lock still works normally. The veil is not a lock; use Super+L to actually lock.
- The leak guard is partial. Tested on GNOME 50 / Wayland: with it off, notification banners drew above the veil and the Super overview showed live window thumbnails. Normal notifications are suppressed, but critical-urgency ones (`notify-send -u critical`) still draw a banner over the veil. It cannot stop touchpad overview gestures or the Activities/dock buttons, and it only works on GNOME. Do not rely on the veil against someone with physical access; lock the screen (Super+L).
- The frost is wallpaper-based, not a blur of your open windows. That is deliberate: it is the only way to guarantee privacy without compositor support.

## License

AGPL-3.0. See [LICENSE](LICENSE). Not affiliated with the original ScreenVeil or its author.
