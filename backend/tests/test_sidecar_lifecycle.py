"""Tests for the sidecar parent-watchdog (orphan prevention)."""

import os
import subprocess
import threading
import time

from app.sidecar_lifecycle import (
    arm_parent_watchdog,
    clear_pid_file,
    shell_alive,
    ui_pid_from_env,
)


def _dead_pid() -> int:
    proc = subprocess.Popen(["true"])
    proc.wait(timeout=10)
    return proc.pid


def test_ui_pid_from_env_parses_and_ignores_junk(monkeypatch):
    monkeypatch.setenv("PA_UI_PID", "4242")
    assert ui_pid_from_env() == 4242

    monkeypatch.setenv("PA_UI_PID", "not-a-pid")
    assert ui_pid_from_env() == 0

    monkeypatch.delenv("PA_UI_PID", raising=False)
    assert ui_pid_from_env() == 0


def test_shell_alive_false_for_dead_pid():
    assert shell_alive(_dead_pid()) is False


def test_shell_alive_true_for_live_pid_without_marker():
    assert shell_alive(os.getpid(), require_marker=False) is True


def test_shell_alive_requires_shell_marker():
    # pytest's cmdline does not look like the desktop shell.
    assert shell_alive(os.getpid(), require_marker=True) is False


def test_shell_alive_rejects_nonpositive_pid():
    assert shell_alive(0) is False
    assert shell_alive(-1) is False


def test_watchdog_is_not_armed_without_ui_pid():
    assert arm_parent_watchdog(0) is None


def test_watchdog_terminates_when_shell_dies():
    dead = _dead_pid()
    fired = threading.Event()
    cleaned = threading.Event()

    thread = arm_parent_watchdog(
        dead,
        interval=0.05,
        on_exit=cleaned.set,
        terminate=fired.set,
    )

    assert thread is not None
    assert fired.wait(timeout=5), "watchdog did not terminate after shell died"
    assert cleaned.is_set(), "cleanup hook did not run"
    thread.join(timeout=5)
    assert not thread.is_alive()


def test_watchdog_stays_armed_while_shell_lives():
    fired = threading.Event()
    thread = arm_parent_watchdog(
        os.getpid(),
        interval=0.05,
        require_marker=False,
        terminate=fired.set,
    )

    assert thread is not None
    time.sleep(0.3)
    assert not fired.is_set(), "watchdog fired while the shell was alive"


def test_clear_pid_file_only_removes_own_lock(tmp_path):
    pid_file = tmp_path / ".pa-backend.pid"

    pid_file.write_text("999999")
    clear_pid_file(pid_file)
    assert pid_file.exists(), "must not delete another process's lock"

    pid_file.write_text(str(os.getpid()))
    clear_pid_file(pid_file)
    assert not pid_file.exists()


def test_clear_pid_file_missing_is_noop(tmp_path):
    clear_pid_file(tmp_path / "missing.pid")
