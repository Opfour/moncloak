"""Smoke tests for veilctl (stdlib only, no display needed)."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VEILCTL = ROOT / "veilctl"


def test_no_daemon_exits_1_with_message(tmp_path):
    env = dict(os.environ, VEIL_SOCK=str(tmp_path / "missing.sock"))
    proc = subprocess.run([str(VEILCTL)], env=env, capture_output=True, text=True)
    assert proc.returncode == 1
    assert "not running" in proc.stderr


def test_veilctl_is_executable():
    assert os.access(VEILCTL, os.X_OK)
