"""Unit tests for veil helpers (need a Python with gi)."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import moncloak as veil


def test_sock_path_prefers_runtime_dir(monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/1234")
    monkeypatch.delenv("MONCLOAK_SOCK", raising=False)
    assert veil._sock_path() == "/run/user/1234/moncloak/moncloak.sock"


def test_sock_path_falls_back_to_cache(monkeypatch):
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    monkeypatch.delenv("MONCLOAK_SOCK", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", "/tmp/xdg-cache")
    assert veil._sock_path() == "/tmp/xdg-cache/moncloak/moncloak.sock"


def test_sock_path_override(monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/1234")
    monkeypatch.setenv("MONCLOAK_SOCK", "/tmp/custom.sock")
    assert veil._sock_path() == "/tmp/custom.sock"


def test_env_int(monkeypatch):
    monkeypatch.setenv("X", "300")
    assert veil._env_int("X") == 300
    monkeypatch.setenv("X", "-5")
    assert veil._env_int("X") == 0
    monkeypatch.setenv("X", "nope")
    assert veil._env_int("X", 0) == 0


def test_neutral_pixbuf():
    pytest.importorskip("PIL")
    pb = veil.neutral_pixbuf(320, 180)
    assert pb is not None
    assert (pb.get_width(), pb.get_height()) == (320, 180)


def test_curtain_pixbuf_neutral(monkeypatch):
    pytest.importorskip("PIL")
    monkeypatch.setattr(veil, "LOOK", "neutral")
    pb = veil.curtain_pixbuf(160, 90)
    assert pb is not None
    assert (pb.get_width(), pb.get_height()) == (160, 90)


def test_bg_settings_missing_schema_returns_none(monkeypatch):
    monkeypatch.setattr(veil, "BG_SCHEMA", "org.nonexistent.moncloak")
    assert veil._bg_settings() is None
    assert veil._wallpaper_candidates() == []
    assert veil.frost_pixbuf(64, 36) is None


def test_already_running(tmp_path):
    import socket

    path = str(tmp_path / "v.sock")
    assert veil._already_running(path) is False
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    srv.listen(1)
    try:
        assert veil._already_running(path) is True
    finally:
        srv.close()
    assert veil._already_running(path) is False


def test_already_running_true_when_probe_times_out(monkeypatch):
    class Hung:
        def settimeout(self, _t):
            pass

        def connect(self, _p):
            raise TimeoutError

        def close(self):
            pass

    monkeypatch.setattr(veil.socket, "socket", lambda *a: Hung())
    assert veil._already_running("/x") is True


def test_rebuild_shows_new_windows_before_destroying_old(monkeypatch):
    log = []

    def stub(name):
        return type(
            "W",
            (),
            dict(
                show_all=lambda s: log.append("show " + name),
                fullscreen=lambda s: None,
                present=lambda s: None,
                hide=lambda s: None,
                destroy=lambda s: log.append("destroy " + name),
            ),
        )()

    monkeypatch.setattr(veil, "lockdown_apply", lambda *a: None)
    v = veil.Veil()
    v.visible = True
    v.windows = [stub("old")]
    monkeypatch.setattr(veil.Gdk.Display, "get_default", staticmethod(lambda: object()))
    monkeypatch.setattr(
        v, "_create_windows", lambda display: v.windows.append(stub("new"))
    )
    v._rebuild()
    assert log == ["show new", "destroy old"]
    assert v.visible is True
    assert len(v.windows) == 1


class FakeSettings:
    def __init__(self, vals):
        self.vals = vals

    def get_value(self, key):
        return self.vals[key]

    def set_value(self, key, value):
        self.vals[key] = value


def _fake_get(store):
    def get(schema, key):
        return store.get((schema, key))

    return get


def _fake_store():
    from gi.repository import GLib

    v = GLib.Variant.parse
    return {
        ("org.gnome.desktop.notifications", "show-banners"): FakeSettings(
            {"show-banners": v(None, "true")}
        ),
        ("org.gnome.mutter", "overlay-key"): FakeSettings(
            {"overlay-key": v(None, "'Super_L'")}
        ),
        ("org.gnome.shell.keybindings", "toggle-overview"): FakeSettings(
            {"toggle-overview": v(None, "['<Super>s']")}
        ),
        ("org.gnome.desktop.wm.keybindings", "switch-applications"): FakeSettings(
            {"switch-applications": v(None, "['<Alt>Tab']")}
        ),
        ("org.gnome.desktop.wm.keybindings", "switch-windows"): FakeSettings(
            {"switch-windows": v(None, "['<Super>Tab']")}
        ),
        ("org.gnome.desktop.interface", "enable-hot-corners"): FakeSettings(
            {"enable-hot-corners": v(None, "true")}
        ),
    }


def test_lockdown_apply_then_restore(tmp_path):
    store = _fake_store()
    state = str(tmp_path / "lockdown.json")
    veil.lockdown_apply(state, _fake_get(store))
    banners = store[("org.gnome.desktop.notifications", "show-banners")]
    assert banners.vals["show-banners"].print_(True) == "false"
    overlay = store[("org.gnome.mutter", "overlay-key")]
    assert overlay.vals["overlay-key"].print_(True) == "''"
    switcher = store[("org.gnome.desktop.wm.keybindings", "switch-applications")]
    assert switcher.vals["switch-applications"].get_strv() == []
    veil.lockdown_restore(state, _fake_get(store))
    assert banners.vals["show-banners"].print_(True) == "true"
    assert overlay.vals["overlay-key"].print_(True) == "'Super_L'"
    assert switcher.vals["switch-applications"].get_strv() == ["<Alt>Tab"]
    import os

    assert not os.path.exists(state)


def test_lockdown_apply_twice_keeps_original(tmp_path):
    store = _fake_store()
    state = str(tmp_path / "lockdown.json")
    veil.lockdown_apply(state, _fake_get(store))
    veil.lockdown_apply(state, _fake_get(store))
    veil.lockdown_restore(state, _fake_get(store))
    banners = store[("org.gnome.desktop.notifications", "show-banners")]
    assert banners.vals["show-banners"].print_(True) == "true"


def test_lockdown_restore_without_state_is_noop(tmp_path):
    store = _fake_store()
    veil.lockdown_restore(str(tmp_path / "none.json"), _fake_get(store))
    banners = store[("org.gnome.desktop.notifications", "show-banners")]
    assert banners.vals["show-banners"].print_(True) == "true"


def test_lockdown_skips_missing_keys(tmp_path):
    store = _fake_store()
    del store[("org.gnome.mutter", "overlay-key")]
    state = str(tmp_path / "lockdown.json")
    veil.lockdown_apply(state, _fake_get(store))
    veil.lockdown_restore(state, _fake_get(store))
    banners = store[("org.gnome.desktop.notifications", "show-banners")]
    assert banners.vals["show-banners"].print_(True) == "true"


def test_set_visible_toggles_lockdown(monkeypatch):
    calls = []
    monkeypatch.setattr(veil, "lockdown_apply", lambda *a: calls.append("apply"))
    monkeypatch.setattr(veil, "lockdown_restore", lambda *a: calls.append("restore"))
    win = type(
        "W",
        (),
        dict(
            show_all=lambda s: None,
            fullscreen=lambda s: None,
            present=lambda s: None,
            hide=lambda s: None,
        ),
    )()
    v = veil.Veil()
    v.windows = [win]
    v.set_visible(True)
    v.set_visible(False)
    assert calls == ["apply", "restore"]


def test_click_does_not_dismiss_veil(monkeypatch):
    from gi.repository import GObject, Gdk, Gtk

    display = Gdk.Display.get_default()
    if display is None:
        pytest.skip("needs a display")
    monkeypatch.setattr(veil, "LOOK", "black")
    v = veil.Veil()
    v._create_windows(display)
    try:
        sig = GObject.signal_lookup("button-press-event", Gtk.Window)
        assert v.windows
        for win in v.windows:
            assert not GObject.signal_has_handler_pending(win, sig, 0, False)
    finally:
        for win in v.windows:
            win.destroy()


@pytest.mark.parametrize("bad", ["a'b", 'a"b', "a%b", "a$b", "a\\b"])
def test_install_rejects_unsafe_path(tmp_path, bad):
    import os
    import shutil
    import subprocess

    d = tmp_path / bad
    d.mkdir()
    shutil.copy(ROOT / "install.sh", d / "install.sh")
    env = dict(os.environ, HOME=str(tmp_path))
    proc = subprocess.run(
        ["bash", str(d / "install.sh")], env=env, capture_output=True, text=True
    )
    assert proc.returncode == 1
    assert "install path" in proc.stderr
    assert not (tmp_path / ".config").exists()


def test_state_path_is_persistent_not_runtime(monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/1234")
    monkeypatch.setenv("XDG_STATE_HOME", "/tmp/st")
    assert veil._state_path() == "/tmp/st/moncloak/lockdown.json"
    monkeypatch.delenv("XDG_STATE_HOME")
    monkeypatch.setenv("HOME", "/home/x")
    assert veil._state_path() == "/home/x/.local/state/moncloak/lockdown.json"


def _win():
    return type(
        "W",
        (),
        dict(
            show_all=lambda s: None,
            fullscreen=lambda s: None,
            present=lambda s: None,
            hide=lambda s: None,
        ),
    )()


def test_max_seconds_failsafe_unveils(monkeypatch):
    armed = {}
    removed = []
    monkeypatch.setattr(veil, "MAX_SECONDS", 7)
    monkeypatch.setattr(veil, "lockdown_apply", lambda *a: None)
    monkeypatch.setattr(veil, "lockdown_restore", lambda *a: None)
    monkeypatch.setattr(
        veil.GLib,
        "timeout_add_seconds",
        lambda secs, cb: armed.update(secs=secs, cb=cb) or 42,
    )
    monkeypatch.setattr(veil.GLib, "source_remove", lambda i: removed.append(i))
    v = veil.Veil()
    v.windows = [_win()]
    v.set_visible(True)
    assert armed["secs"] == 7
    v.set_visible(False)
    assert removed == [42]
    v.set_visible(True)
    armed["cb"]()
    assert v.visible is False


def test_failsafe_off_by_default(monkeypatch):
    armed = []
    monkeypatch.setattr(veil, "MAX_SECONDS", 0)
    monkeypatch.setattr(veil, "lockdown_apply", lambda *a: None)
    monkeypatch.setattr(veil.GLib, "timeout_add_seconds", lambda *a: armed.append(a))
    v = veil.Veil()
    v.windows = [_win()]
    v.set_visible(True)
    assert armed == []


def test_main_version_prints_and_exits(capsys):
    veil.main(["--version"])
    assert veil.__version__ in capsys.readouterr().out


def test_main_restore_only_restores(monkeypatch):
    calls = []
    monkeypatch.setattr(veil, "lockdown_restore", lambda p: calls.append(p))
    monkeypatch.setattr(veil, "_already_running", lambda p: calls.append("probe"))
    veil.main(["--restore"])
    assert calls == [veil.STATE_PATH]


def test_handle_times_out_on_silent_client():
    import socket
    import time

    a, b = socket.socketpair()
    start = time.monotonic()
    veil.handle(a, None)
    assert time.monotonic() - start < 3
    b.close()


def test_manual_set_visible_clears_auto_flag():
    v = veil.Veil()
    v.windows = [type("W", (), dict(hide=lambda self: None))()]
    v._auto_veiled = True
    v.set_visible(False)
    assert v._auto_veiled is False
