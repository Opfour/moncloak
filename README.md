# screenveil-linux

A privacy curtain for your Linux screen. One shortcut, and every monitor turns into frosted glass until you press it again. Nothing is closed, nothing is lost.

Inspired by [ScreenVeil](https://github.com/SalmaGz/ScreenVeil-Download) (Windows, closed source). This is a clean-room reimplementation for Linux: no code from the original, same idea.

## Status: working, frosted overlay

The default and recommended mode is an opaque frosted-glass overlay built from your desktop wallpaper: heavily blurred, grained, darkened, and tinted. It hides everything because it is opaque. There is no screen content underneath to read, and it needs no screenshots, compositor hooks, or permissions.

A GNOME Shell extension for true live blur is included but **off by default**. It is experimental: Mutter's ClutterBlurEffect is a fixed 3x3 kernel, so the live version could not reach privacy-grade blur on a high-resolution display. Snapshot blur is next on the roadmap.

## What it does today

- One shortcut, **Ctrl+Alt+H**, raises the curtain over every monitor; the same shortcut lowers it. `install.sh` registers it as a GNOME custom shortcut pointing at `veilctl toggle`.
- **Escape** or a mouse click also lifts it.
- Opaque frosted overlay by default, generated from the dark or light wallpaper, whichever has more structure. `VEIL_LOOK=black` gives the plain black curtain.
- `veilctl status / veil / unveil / toggle / quit` for scripting.
- 100% offline. No network, no accounts, no telemetry, no special permissions.

## What it does not do (yet)

- Live blur of actual screen content. The optional Shell extension attempts it; snapshot blur is the planned robust version.
- Disguise mode (show a clean wallpaper instead of a frosted one).
- Covering only part of the screen.
- Auto-veil when you step away (idle detection).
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

This installs and starts the `veil.service` systemd user unit (so the daemon survives logins), registers the GNOME shortcut **Ctrl+Alt+H** -> `veilctl toggle`, and leaves the experimental Shell extension disabled.

Toggle manually with `./veilctl toggle` and check state with `./veilctl status`.

For the plain black curtain instead of frost, add `Environment=VEIL_LOOK=black` to the `[Service]` section of `~/.config/systemd/user/veil.service`, then `systemctl --user daemon-reload && systemctl --user restart veil`.

On KDE, add the shortcut in System Settings -> Shortcuts -> Custom Shortcuts with command `veilctl toggle` and binding Ctrl+Alt+H.

## Controls

- Raise or lower: **Ctrl+Alt+H**
- Dismiss while veiled: **Escape**, a mouse click, or Ctrl+Alt+H again
- Status: `./veilctl status`
- Manual: `./veilctl toggle`, `./veilctl veil`, `./veilctl unveil`

## Experimental live blur (optional)

```sh
./install.sh --with-live-blur
```

This copies `gnome-extension/screenveil@local` into `~/.local/share/gnome-shell/extensions`, adds it to `org.gnome.shell enabled-extensions`, and tries to enable it. GNOME scans extension directories and loads extension code only at login, so it activates after one logout and login.

The extension exports `org.screenveil.Veil` over D-Bus with `Show`, `Hide`, `Toggle`, `GetVisible`, `GetBlur`, and `SetBlur`. The daemon uses it when present and falls back to frost windows when it is disabled or absent.

Blur strength is a resolution divisor, not a percentage. `8` renders the clone at one eighth of screen resolution, `1` is mild, `16` is maximum fog. It is remembered in `~/.config/screenveil/blur`:

```sh
gdbus call --session --dest org.screenveil.Veil --object-path /org/screenveil/Veil --method org.screenveil.Veil.SetBlur 8
```

Known issue: on high-resolution displays the clone-based blur can remain partly readable. Use the default frosted overlay if that happens.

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

1. Snapshot blur: the extension or daemon grabs one still of the real screen, downsamples it hard, and displays it full screen. Static but guaranteed unreadable, with the real screen as the base.
2. Compositor blur elsewhere: KWin window rules on KDE, picom blur tags on X11.
3. Disguise mode (clean wallpaper image behind the curtain).
4. Partial covers (pin a box over one app, remove only by shortcut).
5. Auto-veil on idle via logind `IdleHint` / D-Bus.
6. Tray icon, themes, config file, packaging.

## Known limitations

- Wayland decides where windows go, so covering every monitor from every monitor is best-effort; on X11 it is exact.
- While veiled, your screensaver/lock still works normally. The veil is not a lock; use Super+L to actually lock.
- The default frost is wallpaper-based, not a blur of your open windows. That is deliberate: it is the only way to guarantee privacy without compositor support.

## License

AGPL-3.0. See [LICENSE](LICENSE). Not affiliated with the original ScreenVeil or its author.
