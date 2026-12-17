from services.update_recovery import UpdateRecoveryManager
from update_launcher import launch_application


OLD_VERSION = "1.0.0"
NEW_VERSION = "1.1.0"


class FakeProcess:
    def __init__(self, return_code=None):
        self.return_code = return_code
        self.terminated = False

    def poll(self):
        return self.return_code

    def terminate(self):
        self.terminated = True
        self.return_code = 1

    def wait(self, timeout=None):
        return self.return_code

    def kill(self):
        self.terminated = True
        self.return_code = 1


def prepare_pending_update(tmp_path):
    install_root = tmp_path / "install"
    previous = install_root / "versions" / OLD_VERSION
    previous.mkdir(parents=True)
    (previous / "Intentra.exe").write_bytes(b"previous")
    target = install_root / "versions" / NEW_VERSION
    manager = UpdateRecoveryManager(
        install_root,
        tmp_path / "user-data" / "Intentra",
    )
    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")
    target.mkdir()
    (target / "Intentra.exe").write_bytes(b"new")
    return manager, target, previous


def test_launcher_keeps_new_version_after_health_confirmation(tmp_path):
    manager, target, _previous = prepare_pending_update(tmp_path)
    calls = []

    def spawn(arguments, **kwargs):
        calls.append(arguments[0])
        manager.mark_healthy(NEW_VERSION)
        return FakeProcess()

    assert launch_application(manager, spawn=spawn) == 0
    assert calls == [str((target / "Intentra.exe").resolve())]
    assert manager._read_state()["active_version"] == NEW_VERSION


def test_launcher_falls_back_when_new_process_exits_before_health_check(tmp_path):
    manager, target, previous = prepare_pending_update(tmp_path)
    calls = []

    def spawn(arguments, **kwargs):
        calls.append(arguments[0])
        return FakeProcess(return_code=1)

    assert launch_application(manager, spawn=spawn) == 1
    assert calls == [
        str((target / "Intentra.exe").resolve()),
        str((previous / "Intentra.exe").resolve()),
    ]
    assert manager._read_state()["active_version"] == OLD_VERSION


def test_launcher_times_out_health_check_and_terminates_only_new_process(tmp_path):
    manager, target, previous = prepare_pending_update(tmp_path)
    calls = []
    new_process = FakeProcess()

    def spawn(arguments, **kwargs):
        calls.append(arguments[0])
        return new_process if len(calls) == 1 else FakeProcess()

    assert launch_application(
        manager,
        spawn=spawn,
        timeout_seconds=0,
    ) == 1
    assert new_process.terminated is True
    assert calls == [
        str((target / "Intentra.exe").resolve()),
        str((previous / "Intentra.exe").resolve()),
    ]
