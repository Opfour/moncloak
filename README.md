# moncloak

A privacy curtain for your Linux screen. One shortcut, and every monitor turns into frosted glass until you press it again. Nothing is closed, nothing is lost.

Inspired by [ScreenVeil](https://github.com/SalmaGz/ScreenVeil-Download) (Windows, closed source). This is a clean-room reimplementation for Linux: no code from the original, same idea.

## Status: working, frosted overlay

The curtain is an opaque frosted-glass overlay built from your desktop wallpaper: heavily blurred, grained, darkened, and tinted. It hides everything because it is opaque. There is no screen content underneath to read, and it needs no screenshots, compositor hooks, or permissions.

A live window-blur version was tried and removed: Mutter's ClutterBlurEffect is a fixed 3x3 kernel and could not reach privacy-grade blur on a high-resolution display. Snapshot blur is next on the roadmap.

## What it does today

- One shortcut, **Ctrl+Alt+H**, raises the curtain over every monitor; the same shortcut lowers it. `install.sh` registers it as a GNOME custom shortcut pointing at `moncloakctl toggle`.
- **Escape** also lifts it. A mouse click does not (a bumped touchpad corner used to drop the veil).
- Opaque frosted overlay generated from the dark or light wallpaper, whichever has more structure, with a separate frost per monitor so mixed resolutions are not stretched. It refreshes automatically when the GNOME wallpaper changes. `MONCLOAK_LOOK=black` gives the plain black curtain; `MONCLOAK_LOOK=neutral` gives a generated gray frost that never uses your wallpaper.
- `moncloakctl status / veil / unveil / toggle / quit` for scripting. An unknown command exits 2.
- Control socket lives in `$XDG_RUNTIME_DIR/moncloak/moncloak.sock` with an owner-only directory and socket, and the daemon rejects connections from other users.
- Optional auto-veil: set `MONCLOAK_IDLE_SECONDS=300` in the unit environment and the curtain raises itself after that many seconds with no keyboard or mouse input, then lifts when input returns. Off by default, GNOME only.
- GNOME leak guard: while veiled, notification banners, the Super overview key, Alt+Tab (`switch-applications` / `switch-windows`) and hot corners are switched off through gsettings, and restored on unveil, quit, or the next start if the daemon died while veiled. The saved originals live in `~/.local/state/moncloak/lockdown.json` (not tmpfs), so they survive a reboot; `moncloak.py --restore` (or `uninstall.sh`) restores them by hand. Set `MONCLOAK_LOCKDOWN=0` to disable.
- Optional failsafe: `MONCLOAK_MAX_SECONDS=600` lifts the veil by itself after that long, so you can never be locked out if Escape gets no keyboard focus. Off by default.
- 100% offline. No network, no accounts, no telemetry, no special permissions.

## What it does not do (yet)

- Live blur of actual screen content. Snapshot blur is the planned version.
- Disguise mode (show a clean wallpaper instead of a frosted one).
- Covering only part of the screen.
- Tray icon, themes, config file.
- Blocking Alt+Tab / Win+Tab while veiled. Those keys belong to the compositor on Linux; no app can suppress them on Wayland. This feature is Windows-only and stays that way.

## What it takes to run

- Linux with systemd (for the user service; you can run `moncloak.py` by hand without it).
- Python 3 with PyGObject and GTK 3. Ubuntu/Debian: `sudo apt install python3-gi gir1.2-gtk-3.0`. Fedora: `sudo dnf install python3-gobject gtk3`. Arch: `sudo pacman -S python-gobject gtk3`.
  Note: use an interpreter that has `gi`, normally `/usr/bin/python3`; a pyenv `python3` usually does not. Override with `PYTHON=/path/to/python3 ./install.sh`.
- Pillow for the frosted overlay: `sudo apt install python3-pil` (Fedora `python3-pillow`, Arch `python-pillow`). Without it the curtain falls back to black.
- Nothing else. No display server extensions, no root.
- Install path must not contain `'`, `"`, `\`, `%` or `$` (spaces are fine); `install.sh` refuses otherwise.

## Tested on

- Ubuntu, GNOME Shell 50, Wayland, Python 3.12, single monitor: everything in this README, including Escape lifting the veil.
- Code quality at 1.0.0: 31 tests pass locally and in CI, and black, flake8 and pyrefly are clean.
- **Not tested:** multi-monitor setups, X11 sessions, KDE (also sway/Hyprland and other wlroots compositors). Treat those as best-effort.

## Environment variables

Set these as `Environment=` lines in the `[Service]` section of `~/.config/systemd/user/moncloak.service`, then `systemctl --user daemon-reload && systemctl --user restart moncloak`.

| Variable | Default | Meaning |
| --- | --- | --- |
| `MONCLOAK_LOOK` | `frost` | `frost` (blurred wallpaper), `black`, or `neutral` (generated gray frost) |
| `MONCLOAK_IDLE_SECONDS` | `0` (off) | Auto-veil after this many idle seconds (GNOME only) |
| `MONCLOAK_LOCKDOWN` | `1` | `0` disables the GNOME leak guard |
| `MONCLOAK_MAX_SECONDS` | `0` (off) | Lift the veil automatically after this many seconds |
| `MONCLOAK_SOCK` | `$XDG_RUNTIME_DIR/moncloak/moncloak.sock` | Control socket path (set it for `moncloakctl` too) |

## Run it

```sh
./install.sh
```

This installs and starts the `moncloak.service` systemd user unit (so the daemon survives logins) and registers the GNOME shortcut **Ctrl+Alt+H** -> `moncloakctl toggle`. Re-running it updates and restarts the service. If you used this project under its old name (`veil.service`, `screenveil` shortcut), `install.sh` removes those.

Toggle manually with `./moncloakctl toggle` and check state with `./moncloakctl status`. `moncloak.py --version` prints the version.

Auto-veil: set `MONCLOAK_IDLE_SECONDS=300` (see the table above). The daemon polls Mutter's IdleMonitor and lifts the curtain automatically when input returns. If IdleMonitor is unavailable it logs that auto-veil is off.

On KDE, add the shortcut in System Settings -> Shortcuts -> Custom Shortcuts with command `moncloakctl toggle` and binding Ctrl+Alt+H.

## Uninstall

```sh
./uninstall.sh
```

Stops and removes the service, removes the GNOME shortcut, and restores any settings the leak guard changed.

## Controls

- Raise or lower: **Ctrl+Alt+H**
- Dismiss while veiled: **Escape** or Ctrl+Alt+H again
- Status: `./moncloakctl status`
- Manual: `./moncloakctl toggle`, `./moncloakctl veil`, `./moncloakctl unveil`

For a one-off run without installing:

```sh
/usr/bin/python3 moncloak.py &
./moncloakctl toggle
```

## Tests

```sh
pytest tests/
```

The tests cover `moncloakctl`'s protocol and exit codes, the helper logic (socket and state paths, env parsing, frost, leak guard with fake settings, failsafe, single-instance check, window rebuild with stub windows) and the installer's path guard. One test builds real GTK windows and skips without a display. Multi-monitor behaviour and the live compositor are verified by hand. Lint and types: `flake8`, `black --check .`, `pyrefly check`.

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

## Changes

See [CHANGELOG.md](CHANGELOG.md).

## License

AGPL-3.0. See [LICENSE](LICENSE). Not affiliated with ScreenVeil (Windows) or its author; moncloak is an independent Linux project.
