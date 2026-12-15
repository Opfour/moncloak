"""Smoke tests for moncloakctl (stdlib only, no display needed)."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VEILCTL = ROOT / "moncloakctl"


def test_no_daemon_exits_1_with_message(tmp_path):
    env = dict(os.environ, MONCLOAK_SOCK=str(tmp_path / "missing.sock"))
    proc = subprocess.run([str(VEILCTL)], env=env, capture_output=True, text=True)
    assert proc.returncode == 1
    assert "not running" in proc.stderr


def test_unknown_command_reply_exits_2(tmp_path):
    import socket
    import threading

    path = str(tmp_path / "s.sock")
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    srv.listen(1)

    def serve():
        conn, _ = srv.accept()
        conn.recv(64)
        conn.sendall(b"unknown command: nope\n")
        conn.close()

    threading.Thread(target=serve, daemon=True).start()
    env = dict(os.environ, MONCLOAK_SOCK=path)
    proc = subprocess.run(
        [str(VEILCTL), "nope"], env=env, capture_output=True, text=True
    )
    srv.close()
    assert proc.returncode == 2
    assert "unknown command" in proc.stdout


def test_moncloakctl_is_executable():
    assert os.access(VEILCTL, os.X_OK)
