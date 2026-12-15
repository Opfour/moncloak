"""Unit tests for veil helpers (need a Python with gi)."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import veil


def test_sock_path_prefers_runtime_dir(monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/1234")
    monkeypatch.delenv("VEIL_SOCK", raising=False)
    assert veil._sock_path() == "/run/user/1234/screenveil/veil.sock"


def test_sock_path_falls_back_to_cache(monkeypatch):
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    monkeypatch.delenv("VEIL_SOCK", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", "/tmp/xdg-cache")
    assert veil._sock_path() == "/tmp/xdg-cache/screenveil/veil.sock"


def test_sock_path_override(monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/1234")
    monkeypatch.setenv("VEIL_SOCK", "/tmp/custom.sock")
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
    monkeypatch.setattr(veil, "BG_SCHEMA", "org.nonexistent.screenveil")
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
