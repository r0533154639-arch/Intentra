from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

from services.update_recovery import UpdateRecoveryManager
from services.version import APP_VERSION


HEALTH_TIMEOUT_SECONDS = 90
HEALTH_POLL_SECONDS = 0.25


def launch_application(
    manager: UpdateRecoveryManager,
    spawn: Callable[..., object] = subprocess.Popen,
    sleep: Callable[[float], None] = time.sleep,
    timeout_seconds: float = HEALTH_TIMEOUT_SECONDS,
) -> int:
    executable, is_pending_update = manager.startup_selection(APP_VERSION)
    if not is_pending_update:
        spawn([str(executable)], cwd=str(executable.parent), close_fds=True)
        return 0

    pending_state = manager._read_state()
    if pending_state is None or not isinstance(pending_state["pending_version"], str):
        raise RuntimeError("Intentra pending update state is invalid")
    target_version = pending_state["pending_version"]
    process = spawn([str(executable)], cwd=str(executable.parent), close_fds=True)
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        state = manager._read_state()
        if (
            state is not None
            and state["phase"] == "healthy"
            and state["active_version"] == target_version
        ):
            return 0
        return_code = process.poll()
        if return_code is not None:
            break
        sleep(HEALTH_POLL_SECONDS)

    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)

    fallback = manager.fail_pending_update()
    spawn([str(fallback)], cwd=str(fallback.parent), close_fds=True)
    return 1


def main() -> int:
    executable = Path(sys.executable).resolve()
    manager = UpdateRecoveryManager(executable.parent)
    return launch_application(manager)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                None,
                f"Intentra could not safely start or recover: {exc}",
                "Intentra recovery",
                0x10,
            )
        except (AttributeError, OSError):
            pass
        raise SystemExit(1)
