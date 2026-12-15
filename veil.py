#!/usr/bin/env python3
"""ScreenVeil minimal veil daemon (Linux).

One opaque, borderless window per monitor. `veilctl toggle` (or a desktop
shortcut bound to it) raises or lowers the curtain. Escape or a click also
lifts it. No blur, no tray, no network: a sketch you can read in one sitting.

Run with a Python that has PyGObject, e.g. /usr/bin/python3 on Ubuntu.
AGPL-3.0. See LICENSE.
"""

import os
import signal
import socket
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

SOCK_PATH = os.environ.get(
    "VEIL_SOCK",
    os.path.join(
        os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")),
        "screenveil",
        "veil.sock",
    ),
)


class Veil:
    """One window per monitor, shown and hidden as a unit."""

    def __init__(self):
        self.visible = False
        self.windows = []

    def build(self):
        display = Gdk.Display.get_default()
        screen = display.get_default_screen()
        for i in range(display.get_n_monitors()):  # Wayland-safe (X11 has get_monitors())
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

    def set_visible(self, visible):
        for win in self.windows:
            if visible:
                win.show_all()
                win.fullscreen()
            else:
                win.hide()
        self.visible = visible

    def quit(self):
        for win in self.windows:
            win.destroy()
        Gtk.main_quit()

    def _on_draw(self, _win, cr):
        cr.set_source_rgb(0.0, 0.0, 0.0)
        cr.paint()
        return True  # keep GTK from painting over the black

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


def handle(conn, veil):
    try:
        with conn:
            command = conn.recv(64).decode(errors="replace").strip().lower()
            conn.sendall(dispatch(command, veil).encode() + b"\n")
    except OSError:
        pass


def main():
    veil = Veil()
    veil.build()
    veil.set_visible(False)

    os.makedirs(os.path.dirname(SOCK_PATH), exist_ok=True)
    if os.path.exists(SOCK_PATH):
        os.unlink(SOCK_PATH)
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(SOCK_PATH)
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
