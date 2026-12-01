"""Sidecar lifecycle helpers.

Tauri stops the backend on a normal window close (`WindowEvent::CloseRequested`),
but if the UI process dies from a signal (logout, desktop crash, SIGKILL) that
handler never runs. The backend then survives as an orphan, keeps the PID lock
and blocks the next launch with exit code 1.

The shell passes its own PID as `PA_UI_PID`; a daemon thread exits this process
when that PID disappears or no longer looks like the desktop shell. It also
works through the PyInstaller one-file bootloader, which sits between the shell
and the Python process.
"""

from __future__ import annotations

import logging
import os
import signal
import threading
from typing import Callable, Optional

logger = logging.getLogger("PromptArchitect")

# The packaged binary is `/usr/bin/prompt-architect-ui`; `tauri dev` runs
# `target/debug/prompt-architect-ui`. Both contain this marker.
SHELL_CMDLINE_MARKERS = ("prompt-architect-ui", "prompt_architect_ui")


def _read_cmdline(pid: int) -> Optional[str]:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as handle:
            return handle.read().replace(b"\x00", b" ").decode("utf-8", "replace")
    except OSError:
        return None


def shell_alive(pid: int, *, require_marker: bool = True) -> bool:
    """Return True while `pid` exists and still looks like the desktop shell.

    `require_marker=False` only checks existence; it exists for tests and for
    platforms without `/proc`.
    """
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # Exists, but not owned by us: it cannot be our shell.
        return False

    if not require_marker:
        return True
    cmdline = _read_cmdline(pid)
    if cmdline is None:
        # No /proc (non-Linux): existence is the best signal available.
        return True
    return any(marker in cmdline for marker in SHELL_CMDLINE_MARKERS)


def clear_pid_file(pid_file: "os.PathLike[str] | str", pid: Optional[int] = None) -> None:
    """Remove the lock file if it still belongs to `pid` (default: this process)."""
    own_pid = os.getpid() if pid is None else pid
    try:
        current = open(pid_file, "r", encoding="utf-8").read().strip()
    except OSError:
        return
    if current == str(own_pid):
        try:
            os.unlink(pid_file)
        except OSError:
            pass


def arm_parent_watchdog(
    ui_pid: int,
    *,
    interval: float = 2.0,
    on_exit: Optional[Callable[[], None]] = None,
    terminate: Optional[Callable[[], None]] = None,
    require_marker: bool = True,
) -> Optional[threading.Thread]:
    """Watch `ui_pid` and terminate this process when it disappears.

    Returns the daemon thread, or None when `ui_pid` is not set (development
    runs started by hand, where there is no shell to follow).
    """
    if not ui_pid or ui_pid <= 0:
        return None

    stop = threading.Event()

    def _default_terminate() -> None:
        signal.raise_signal(signal.SIGTERM)

    def _watch() -> None:
        while not stop.wait(interval):
            if shell_alive(ui_pid, require_marker=require_marker):
                continue
            logger.warning(
                "Desktop shell (PID %s) is gone; shutting down sidecar.", ui_pid
            )
            if on_exit is not None:
                try:
                    on_exit()
                except Exception:  # pragma: no cover - cleanup must never block exit
                    logger.exception("Sidecar cleanup hook failed")
            (terminate or _default_terminate)()
            return

    thread = threading.Thread(target=_watch, name="shell-watchdog", daemon=True)
    thread.start()
    return thread


def ui_pid_from_env() -> int:
    """Parse PA_UI_PID, returning 0 when unset or invalid."""
    raw = os.environ.get("PA_UI_PID", "").strip()
    try:
        return int(raw)
    except ValueError:
        return 0
