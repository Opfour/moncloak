#!/usr/bin/env python3
"""moncloak: a privacy curtain for every monitor (Linux).

One borderless window per monitor. `moncloakctl toggle` (or a desktop shortcut
bound to it) raises or lowers the curtain. Escape also lifts it; a click does
not, so a bumped touchpad cannot drop the veil.

Look: a frosted-glass overlay built from your desktop wallpaper (blurred and
tinted), or a plain black curtain with MONCLOAK_LOOK=black. This is not a live
blur of the screen: on GNOME/Wayland an ordinary app cannot blur what is
behind it, so the frost is generated from the wallpaper instead.

Run with a Python that has PyGObject, e.g. /usr/bin/python3 on Ubuntu.
AGPL-3.0. See LICENSE.
"""

import json
import os
import signal
import socket
import struct
import sys

import gi

__version__ = "1.0.0rc1"

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk


def _sock_path():
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        base = os.path.join(runtime, "moncloak")
    else:
        base = os.path.join(
            os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")),
            "moncloak",
        )
    return os.environ.get("MONCLOAK_SOCK", os.path.join(base, "moncloak.sock"))


SOCK_PATH = _sock_path()

LOOK = os.environ.get("MONCLOAK_LOOK", "frost").lower()
TINT = (0.06, 0.07, 0.10, 0.45)


def _env_int(name, default=0):
    try:
        return max(0, int(os.environ.get(name, str(default))))
    except ValueError:
        return default


IDLE_SECONDS = _env_int("MONCLOAK_IDLE_SECONDS", 0)


BG_SCHEMA = "org.gnome.desktop.background"


def _settings(schema, key=None):
    """Gio.Settings for schema, or None where the schema (or key) is not
    installed (Gio.Settings.new aborts the whole process on a missing schema)."""
    src = Gio.SettingsSchemaSource.get_default()
    found = src.lookup(schema, True) if src else None
    if found is None or (key is not None and not found.has_key(key)):
        return None
    return Gio.Settings.new(schema)


def _bg_settings():
    return _settings(BG_SCHEMA)


# While veiled, switch off what would leak screen content past the curtain:
# notification banners, and the overview / window switcher keys (GNOME only).
# Values are GVariant text. Originals are saved to STATE_PATH and restored on
# unveil, quit, and the next start (covers a crash while veiled).
LOCKDOWN = (
    ("org.gnome.desktop.notifications", "show-banners", "false"),
    ("org.gnome.mutter", "overlay-key", "''"),
    ("org.gnome.shell.keybindings", "toggle-overview", "@as []"),
    ("org.gnome.desktop.wm.keybindings", "switch-applications", "@as []"),
    ("org.gnome.desktop.wm.keybindings", "switch-windows", "@as []"),
    ("org.gnome.desktop.interface", "enable-hot-corners", "false"),
)


def _state_path():
    """Persistent (not tmpfs): dconf keeps the disabled values across a reboot,
    so the saved originals must survive one too."""
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "state"
    )
    return os.path.join(base, "moncloak", "lockdown.json")


STATE_PATH = _state_path()
LOCKDOWN_ON = _env_int("MONCLOAK_LOCKDOWN", 1)
MAX_SECONDS = _env_int("MONCLOAK_MAX_SECONDS", 0)


def lockdown_apply(path, get=_settings):
    if not LOCKDOWN_ON or os.path.exists(path):
        return
    saved, targets = {}, []
    for schema, key, off in LOCKDOWN:
        s = get(schema, key)
        if s is not None:
            saved[schema + " " + key] = s.get_value(key).print_(True)
            targets.append((s, key, off))
    if not targets:
        return
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path, "w") as f:
        json.dump(saved, f)
    for s, key, off in targets:
        s.set_value(key, GLib.Variant.parse(None, off))
    Gio.Settings.sync()


def lockdown_restore(path, get=_settings):
    try:
        with open(path) as f:
            saved = json.load(f)
    except OSError:
        return
    except ValueError:
        saved = {}
    for name, text in saved.items():
        schema, key = name.split(" ")
        s = get(schema, key)
        if s is not None:
            s.set_value(key, GLib.Variant.parse(None, text))
    Gio.Settings.sync()
    try:
        os.unlink(path)
    except OSError:
        pass


def _wallpaper_candidates():
    """Existing wallpaper files from GNOME settings, dark and light."""
    paths = []
    try:
        settings = _bg_settings()
        if settings is None:
            return paths
        for key in ("picture-uri-dark", "picture-uri"):
            uri = settings.get_string(key)
            if uri:
                path = Gio.File.new_for_uri(uri).get_path()
                if path and os.path.exists(path) and path not in paths:
                    paths.append(path)
    except GLib.Error:
        pass
    return paths


def _pixbuf_from_rgb(data, width, height):
    try:
        return GdkPixbuf.Pixbuf.new_from_bytes(
            GLib.Bytes.new(data),
            GdkPixbuf.Colorspace.RGB,
            False,
            8,
            width,
            height,
            width * 3,
        )
    except GLib.Error:
        return None


def frost_pixbuf(width, height):
    """Blurred, darkened wallpaper scaled to cover width x height.

    Picks whichever wallpaper has more visual structure, so a near-black
    wallpaper does not turn into a flat grey sheet.
    """
    try:
        from PIL import Image, ImageEnhance, ImageFilter, ImageStat
    except ImportError:
        return None
    candidates = _wallpaper_candidates()
    if not candidates:
        return None
    best = None
    best_score = -1.0
    for path in candidates:
        try:
            with Image.open(path) as probe:
                grey = probe.convert("L").resize((64, 36), Image.LANCZOS)
                score = ImageStat.Stat(grey).stddev[0]
        except Exception:
            continue
        if score > best_score:
            best, best_score = path, score
    if not best:
        return None
    try:
        img = Image.open(best).convert("RGB")
        scale = max(width / img.width, height / img.height)
        img = img.resize(
            (int(img.width * scale) + 1, int(img.height * scale) + 1),
            Image.LANCZOS,
        )
        left = max(0, (img.width - width) // 2)
        top = max(0, (img.height - height) // 2)
        img = img.crop((left, top, left + width, top + height))
        # Downscale, blur, add frost grain, upscale: cheap heavy frost.
        small = img.resize((max(1, width // 8), max(1, height // 8)), Image.LANCZOS)
        small = small.filter(ImageFilter.GaussianBlur(radius=6))
        grain = Image.effect_noise(small.size, 10).convert("RGB")
        small = Image.blend(small, grain, 0.05)
        img = small.resize((width, height), Image.LANCZOS)
        img = ImageEnhance.Brightness(img).enhance(0.7)
        img = ImageEnhance.Contrast(img).enhance(1.1)
        data = img.tobytes()
    except Exception:
        return None
    return _pixbuf_from_rgb(data, width, height)


def neutral_pixbuf(width, height):
    """Opaque neutral frosted texture that never uses the wallpaper."""
    try:
        from PIL import Image, ImageEnhance, ImageFilter
    except ImportError:
        return None
    try:
        sw = max(1, width // 8)
        sh = max(1, height // 8)
        top = (24, 28, 36)
        bottom = (42, 48, 60)
        grad = Image.new("RGB", (1, sh))
        for y in range(sh):
            t = y / max(1, sh - 1)
            grad.putpixel(
                (0, y),
                tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3)),
            )
        img = grad.resize((sw, sh))
        noise = Image.effect_noise((sw, sh), 24).convert("L")
        noise = noise.filter(ImageFilter.GaussianBlur(radius=max(1, sw // 12)))
        noise_rgb = Image.merge("RGB", (noise, noise, noise))
        img = Image.blend(img, noise_rgb, 0.12)
        img = img.resize((width, height), Image.LANCZOS)
        grain = Image.effect_noise((width, height), 6).convert("RGB")
        img = Image.blend(img, grain, 0.03)
        img = ImageEnhance.Brightness(img).enhance(0.85)
        data = img.tobytes()
    except Exception:
        return None
    return _pixbuf_from_rgb(data, width, height)


def curtain_pixbuf(width, height):
    if LOOK == "neutral":
        return neutral_pixbuf(width, height)
    return frost_pixbuf(width, height)


class Veil:
    """One window per monitor, shown and hidden as a unit."""

    def __init__(self):
        self.visible = False
        self.windows = []
        self.monitors = []
        self._bg = None
        self._auto_veiled = False
        self._idle_proxy = None
        self._rebuild_id = None
        self._failsafe_id = None
        self._watched = []

    def build(self):
        display = Gdk.Display.get_default()
        if display is None:
            print("moncloak:no display", file=sys.stderr)
            return False
        self._create_windows(display)
        display.connect("monitor-added", self._on_monitors_changed)
        display.connect("monitor-removed", self._on_monitors_changed)
        if LOOK == "frost":
            self._watch_wallpaper()
        if IDLE_SECONDS > 0:
            self._start_idle_monitor()
        return True

    def _on_monitors_changed(self, *_args):
        if self._rebuild_id is None:
            self._rebuild_id = GLib.timeout_add(300, self._rebuild)

    def _rebuild(self):
        self._rebuild_id = None
        display = Gdk.Display.get_default()
        if display is None:
            return False
        old = self.windows
        self.windows = []
        self._create_windows(display)
        if self.visible:
            self.set_visible(True, auto=self._auto_veiled)  # cover before uncovering
        for win in old:
            win.destroy()
        return False

    def _create_windows(self, display):
        screen = display.get_default_screen()
        self.monitors = []
        # get_monitor(i) is Wayland-safe (X11 has get_monitors())
        for i in range(display.get_n_monitors()):
            geo = display.get_monitor(i).get_geometry()
            self.monitors.append((geo.width, geo.height))
        for i, (mw, mh) in enumerate(self.monitors):
            win = Gtk.Window()
            win.set_title("moncloak")
            win.set_decorated(False)
            win.set_skip_taskbar_hint(True)
            win.set_skip_pager_hint(True)
            win.set_keep_above(True)
            win.set_type_hint(Gdk.WindowTypeHint.SPLASHSCREEN)
            win.connect("draw", self._on_draw)
            win.connect("key-press-event", self._on_key)
            win.connect("delete-event", lambda *_: self.quit())
            win.fullscreen_on_monitor(screen, i)
            win._veil_frost = curtain_pixbuf(mw, mh) if LOOK != "black" else None
            self.windows.append(win)
        current = [display.get_monitor(i) for i in range(display.get_n_monitors())]
        for mon in current:
            if mon not in self._watched:
                mon.connect("notify::geometry", self._on_monitors_changed)
        self._watched = current

    def _start_idle_monitor(self):
        try:
            conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            self._idle_proxy = Gio.DBusProxy.new_sync(
                conn,
                Gio.DBusProxyFlags.NONE,
                None,
                "org.gnome.Mutter.IdleMonitor",
                "/org/gnome/Mutter/IdleMonitor/Core",
                "org.gnome.Mutter.IdleMonitor",
                None,
            )
        except GLib.Error:
            self._idle_proxy = None
            print("moncloak:IdleMonitor unavailable; auto-veil off", file=sys.stderr)
            return
        GLib.timeout_add_seconds(2, self._poll_idle)
        print("moncloak:auto-veil after %d s idle" % IDLE_SECONDS, file=sys.stderr)

    def _poll_idle(self):
        if self._idle_proxy is None:
            return False
        try:
            result = self._idle_proxy.call_sync(
                "GetIdletime", None, Gio.DBusCallFlags.NONE, 1000, None
            )
            idle_ms = int(result.unpack()[0])
        except GLib.Error:
            self._idle_proxy = None
            print("moncloak:IdleMonitor lost; auto-veil off", file=sys.stderr)
            return False
        idle_s = idle_ms / 1000.0
        if idle_s >= IDLE_SECONDS and not self.visible:
            self.set_visible(True, auto=True)
        elif idle_s < IDLE_SECONDS and self._auto_veiled:
            self.set_visible(False)
        return True

    def _watch_wallpaper(self):
        settings = _bg_settings()
        if settings is None:
            return
        self._bg = settings
        settings.connect("changed::picture-uri", self._on_wallpaper_changed)
        settings.connect("changed::picture-uri-dark", self._on_wallpaper_changed)

    def _on_wallpaper_changed(self, *_args):
        self.refresh_frost()

    def refresh_frost(self):
        if LOOK == "black" or not self.windows:
            return
        for win, (mw, mh) in zip(self.windows, self.monitors):
            win._veil_frost = curtain_pixbuf(mw, mh)
            win.queue_draw()
        print("moncloak:wallpaper changed; frost refreshed", file=sys.stderr)

    def set_visible(self, visible, auto=False):
        self._auto_veiled = auto and visible
        if not self.windows:
            print("moncloak:no display; cannot show", file=sys.stderr)
            return
        if visible:
            lockdown_apply(STATE_PATH)
            if MAX_SECONDS > 0 and self._failsafe_id is None:
                self._failsafe_id = GLib.timeout_add_seconds(
                    MAX_SECONDS, self._failsafe
                )
        else:
            lockdown_restore(STATE_PATH)
            if self._failsafe_id is not None:
                GLib.source_remove(self._failsafe_id)
                self._failsafe_id = None
        for win in self.windows:
            if visible:
                win.show_all()
                win.fullscreen()
                win.present()
            else:
                win.hide()
        self.visible = visible

    def _failsafe(self):
        """MONCLOAK_MAX_SECONDS elapsed: lift the veil so you are never locked out."""
        self._failsafe_id = None
        self.set_visible(False)
        return False

    def quit(self):
        lockdown_restore(STATE_PATH)
        for win in self.windows:
            win.destroy()
        Gtk.main_quit()

    def _on_draw(self, win, cr):
        frost = getattr(win, "_veil_frost", None)
        if frost is not None:
            w = max(1, win.get_allocated_width())
            h = max(1, win.get_allocated_height())
            cr.save()
            cr.scale(w / frost.get_width(), h / frost.get_height())
            Gdk.cairo_set_source_pixbuf(cr, frost, 0.0, 0.0)
            cr.paint()
            cr.restore()
            cr.set_source_rgba(*TINT)
            cr.paint()
        else:
            cr.set_source_rgb(0.0, 0.0, 0.0)
            cr.paint()
        return True  # keep GTK from painting over the curtain

    def _on_key(self, _win, event):
        if event.keyval == Gdk.KEY_Escape:
            self.set_visible(False)
            return True
        return False


def dispatch(command, veil):
    """One-line protocol: veil | unveil | toggle | status | quit."""
    if command == "veil":
        veil.set_visible(True)
    elif command == "unveil":
        veil.set_visible(False)
    elif command == "toggle":
        veil.set_visible(not veil.visible)
    elif command == "quit":
        veil.quit()
    elif command == "status":
        return "veiled" if veil.visible else "unveiled"
    else:
        return "unknown command: %s" % command
    return "veiled" if veil.visible else "unveiled"


def _peer_uid(conn):
    try:
        raw = conn.getsockopt(
            socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")
        )
        _pid, uid, _gid = struct.unpack("3i", raw)
        return uid
    except (AttributeError, OSError):
        return None


def handle(conn, veil):
    try:
        with conn:
            uid = _peer_uid(conn)
            if uid is not None and uid != os.getuid():
                conn.sendall(b"denied\n")
                return
            conn.settimeout(1.0)
            command = conn.recv(64).decode(errors="replace").strip().lower()
            conn.sendall(dispatch(command, veil).encode() + b"\n")
    except OSError:
        pass


def _already_running(path):
    probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    probe.settimeout(1.0)
    try:
        probe.connect(path)
    except (ConnectionRefusedError, FileNotFoundError):
        return False
    except OSError:
        return True  # timeout, full backlog, etc.: a daemon may be alive
    else:
        return True
    finally:
        probe.close()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--version" in argv:
        print("moncloak %s" % __version__)
        return
    if "--restore" in argv:
        lockdown_restore(STATE_PATH)
        return
    if _already_running(SOCK_PATH):
        print("moncloak:already running (%s)" % SOCK_PATH, file=sys.stderr)
        return
    lockdown_restore(STATE_PATH)  # left over if a previous run died while veiled
    veil = Veil()
    if not veil.build():
        sys.exit(1)
    veil.set_visible(False)

    sock_dir = os.path.dirname(SOCK_PATH)
    os.umask(0o077)
    os.makedirs(sock_dir, mode=0o700, exist_ok=True)
    try:
        os.chmod(sock_dir, 0o700)
    except OSError:
        pass
    if os.path.exists(SOCK_PATH):
        os.unlink(SOCK_PATH)
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(SOCK_PATH)
    try:
        os.chmod(SOCK_PATH, 0o600)
    except OSError:
        pass
    server.listen(8)
    server.setblocking(False)

    def on_readable(_src, _cond):
        try:
            conn, _ = server.accept()
        except OSError:
            return True
        handle(conn, veil)
        return True

    GLib.io_add_watch(server, GLib.PRIORITY_DEFAULT, GLib.IO_IN, on_readable)

    def stop(_signum, _frame):
        veil.quit()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    print("moncloak daemon ready: %s" % SOCK_PATH, file=sys.stderr)
    try:
        Gtk.main()
    finally:
        try:
            os.unlink(SOCK_PATH)
        except OSError:
            pass


if __name__ == "__main__":
    main()
