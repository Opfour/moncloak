#!/usr/bin/env python3
"""ScreenVeil minimal veil daemon (Linux).

One borderless window per monitor. `veilctl toggle` (or a desktop shortcut
bound to it) raises or lowers the curtain. Escape or a click also lifts it.

Look: a frosted-glass overlay built from your desktop wallpaper (blurred and
tinted), or a plain black curtain with VEIL_LOOK=black. This is not a live
blur of the screen: on GNOME/Wayland an ordinary app cannot blur what is
behind it, so the frost is generated from the wallpaper instead.

Run with a Python that has PyGObject, e.g. /usr/bin/python3 on Ubuntu.
AGPL-3.0. See LICENSE.
"""

import os
import signal
import socket
import struct
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk

def _sock_path():
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        base = os.path.join(runtime, "screenveil")
    else:
        base = os.path.join(
            os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")),
            "screenveil",
        )
    return os.environ.get("VEIL_SOCK", os.path.join(base, "veil.sock"))


SOCK_PATH = _sock_path()

LOOK = os.environ.get("VEIL_LOOK", "frost").lower()
TINT = (0.06, 0.07, 0.10, 0.45)


def _wallpaper_candidates():
    """Existing wallpaper files from GNOME settings, dark and light."""
    paths = []
    try:
        settings = Gio.Settings.new("org.gnome.desktop.background")
        for key in ("picture-uri-dark", "picture-uri"):
            uri = settings.get_string(key)
            if uri:
                path = Gio.File.new_for_uri(uri).get_path()
                if path and os.path.exists(path) and path not in paths:
                    paths.append(path)
    except GLib.Error:
        pass
    return paths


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
    try:
        return GdkPixbuf.Pixbuf.new_from_bytes(
            GLib.Bytes.new(data), GdkPixbuf.Colorspace.RGB, False, 8,
            width, height, width * 3,
        )
    except GLib.Error:
        return None



class Veil:
    """One window per monitor, shown and hidden as a unit."""

    def __init__(self):
        self.visible = False
        self.windows = []
        self.frost = None
        self.width = 0
        self.height = 0
        self._bg = None

    def build(self):
        display = Gdk.Display.get_default()
        if display is None:
            print("veil: no display yet; controller-only mode", file=sys.stderr)
            return
        screen = display.get_default_screen()
        width = height = 0
        for i in range(display.get_n_monitors()):  # Wayland-safe (X11 has get_monitors())
            geo = display.get_monitor(i).get_geometry()
            width = max(width, geo.width)
            height = max(height, geo.height)
        self.width, self.height = width, height
        if LOOK != "black":
            self.frost = frost_pixbuf(width, height)
        for i in range(display.get_n_monitors()):
            win = Gtk.Window()
            win.set_title("ScreenVeil")
            win.set_decorated(False)
            win.set_skip_taskbar_hint(True)
            win.set_skip_pager_hint(True)
            win.set_keep_above(True)
            win.set_type_hint(Gdk.WindowTypeHint.SPLASHSCREEN)
            win.connect("draw", self._on_draw)
            win.connect("key-press-event", self._on_key)
            win.connect("button-press-event", lambda *_: self.set_visible(False))
            win.connect("delete-event", lambda *_: self.quit())
            win.fullscreen_on_monitor(screen, i)
            self.windows.append(win)
        if LOOK != "black":
            self._watch_wallpaper()

    def _watch_wallpaper(self):
        try:
            settings = Gio.Settings.new("org.gnome.desktop.background")
        except GLib.Error:
            return
        self._bg = settings
        settings.connect("changed::picture-uri", self._on_wallpaper_changed)
        settings.connect("changed::picture-uri-dark", self._on_wallpaper_changed)

    def _on_wallpaper_changed(self, *_args):
        self.refresh_frost()

    def refresh_frost(self):
        if LOOK == "black" or not self.windows or not self.width:
            return
        self.frost = frost_pixbuf(self.width, self.height)
        for win in self.windows:
            win.queue_draw()
        print("veil: wallpaper changed; frost refreshed", file=sys.stderr)

    def set_visible(self, visible):
        if not self.windows:
            print("veil: no display; cannot show", file=sys.stderr)
            return
        for win in self.windows:
            if visible:
                win.show_all()
                win.fullscreen()
                win.present()
            else:
                win.hide()
        self.visible = visible

    def quit(self):
        for win in self.windows:
            win.destroy()
        Gtk.main_quit()

    def _on_draw(self, win, cr):
        if self.frost is not None:
            w = max(1, win.get_allocated_width())
            h = max(1, win.get_allocated_height())
            cr.save()
            cr.scale(w / self.frost.get_width(), h / self.frost.get_height())
            Gdk.cairo_set_source_pixbuf(cr, self.frost, 0.0, 0.0)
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
            command = conn.recv(64).decode(errors="replace").strip().lower()
            conn.sendall(dispatch(command, veil).encode() + b"\n")
    except OSError:
        pass


def main():
    veil = Veil()
    veil.build()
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

    print("veil daemon ready: %s" % SOCK_PATH, file=sys.stderr)
    try:
        Gtk.main()
    finally:
        try:
            os.unlink(SOCK_PATH)
        except OSError:
            pass


if __name__ == "__main__":
    main()
