import json

import pytest

from services.update_recovery import UpdateRecoveryManager


OLD_VERSION = "1.0.0"
NEW_VERSION = "1.1.0"


def make_manager(tmp_path):
    install_root = tmp_path / "install"
    previous = install_root / "versions" / OLD_VERSION
    previous.mkdir(parents=True)
    (previous / "Intentra.exe").write_bytes(b"known-good app")
    user_data_root = tmp_path / "user-data" / "Intentra"
    user_data_root.mkdir(parents=True)
    manager = UpdateRecoveryManager(install_root, user_data_root)
    return manager, install_root, user_data_root, previous


def test_successful_update_keeps_previous_build_and_marks_new_build_healthy(tmp_path):
    manager, install_root, _user_data_root, previous = make_manager(tmp_path)
    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")
    target = install_root / "versions" / NEW_VERSION
    target.mkdir()
    (target / "Intentra.exe").write_bytes(b"new app")

    selected, pending = manager.startup_selection()

    assert selected == (target / "Intentra.exe").resolve()
    assert pending is True
    assert manager.mark_healthy(NEW_VERSION) is True
    state = manager._read_state()
    assert state["active_version"] == NEW_VERSION
    assert state["phase"] == "healthy"
    assert (previous / "Intentra.exe").read_bytes() == b"known-good app"


def test_missing_active_version_recovers_to_retained_previous_build(tmp_path):
    manager, install_root, _user_data_root, previous = make_manager(tmp_path)
    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")
    current = install_root / "versions" / NEW_VERSION
    current.mkdir()
    (current / "Intentra.exe").write_bytes(b"new app")
    manager.startup_selection()
    manager.mark_healthy(NEW_VERSION)
    (current / "Intentra.exe").unlink()

    executable, is_pending = manager.startup_selection()

    assert executable == (previous / "Intentra.exe").resolve()
    assert is_pending is False
    state = manager._read_state()
    assert state["active_version"] == OLD_VERSION
    assert state["phase"] == "rollback"


def test_legacy_flat_install_remains_available_as_rollback_target(tmp_path):
    install_root = tmp_path / "install"
    install_root.mkdir()
    legacy_executable = install_root / "Intentra.exe"
    legacy_executable.write_bytes(b"legacy known-good app")
    user_data_root = tmp_path / "user-data" / "Intentra"
    user_data_root.mkdir(parents=True)
    manager = UpdateRecoveryManager(install_root, user_data_root)
    manager.prepare_update(NEW_VERSION, OLD_VERSION, "legacy")
    target = install_root / "versions" / NEW_VERSION
    target.mkdir(parents=True)
    (target / "Intentra.exe").write_bytes(b"versioned app")
    manager.startup_selection()

    fallback = manager.fail_pending_update()

    assert fallback == legacy_executable.resolve()
    assert legacy_executable.read_bytes() == b"legacy known-good app"


def test_first_versioned_launch_health_checks_legacy_upgrade(tmp_path):
    install_root = tmp_path / "install"
    install_root.mkdir()
    legacy_executable = install_root / "Intentra.exe"
    legacy_executable.write_bytes(b"legacy known-good app")
    target = install_root / "versions" / NEW_VERSION
    target.mkdir(parents=True)
    (target / "Intentra.exe").write_bytes(b"new version")
    user_data_root = tmp_path / "user-data" / "Intentra"
    user_data_root.mkdir(parents=True)
    manager = UpdateRecoveryManager(install_root, user_data_root)

    selected, pending = manager.startup_selection(NEW_VERSION)

    assert selected == (target / "Intentra.exe").resolve()
    assert pending is True
    assert manager.fail_pending_update() == legacy_executable.resolve()
    assert legacy_executable.read_bytes() == b"legacy known-good app"


def test_failed_installer_launch_cancels_pending_state(tmp_path):
    manager, _install_root, _user_data_root, previous = make_manager(tmp_path)

    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")
    manager.cancel_update()
    executable, is_pending = manager.startup_selection()

    assert executable == (previous / "Intentra.exe").resolve()
    assert is_pending is False
    assert manager._read_state()["pending_version"] is None


def test_next_old_app_launch_clears_interrupted_install_state(tmp_path):
    manager, _install_root, _user_data_root, previous = make_manager(tmp_path)
    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")

    manager.reconcile_runtime_start(OLD_VERSION, "versions")

    state = manager._read_state()
    assert state["phase"] == "healthy"
    assert state["pending_version"] is None
    assert manager.resolve_executable(state["active_version"], state["active_location"]) == (
        previous / "Intentra.exe"
    ).resolve()


def test_next_previous_app_launch_records_failed_health_attempt(tmp_path):
    manager, install_root, _user_data_root, previous = make_manager(tmp_path)
    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")
    target = install_root / "versions" / NEW_VERSION
    target.mkdir()
    (target / "Intentra.exe").write_bytes(b"failed app")
    manager.startup_selection()

    manager.reconcile_runtime_start(OLD_VERSION, "versions")

    state = manager._read_state()
    assert state["phase"] == "rollback"
    assert state["failed_versions"] == [NEW_VERSION]
    assert manager.resolve_executable(state["active_version"], state["active_location"]) == (
        previous / "Intentra.exe"
    ).resolve()


def test_interrupted_install_with_missing_new_executable_recovers_previous(tmp_path):
    manager, _install_root, _user_data_root, previous = make_manager(tmp_path)
    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")

    executable, is_pending = manager.startup_selection()

    assert executable == (previous / "Intentra.exe").resolve()
    assert is_pending is False
    state = manager._read_state()
    assert state["phase"] == "rollback"
    assert state["failed_versions"] == [NEW_VERSION]


def test_failed_health_check_restores_previous_without_retry_loop(tmp_path):
    manager, install_root, _user_data_root, previous = make_manager(tmp_path)
    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")
    target = install_root / "versions" / NEW_VERSION
    target.mkdir()
    (target / "Intentra.exe").write_bytes(b"unhealthy app")
    manager.startup_selection()

    fallback = manager.fail_pending_update()

    assert fallback == (previous / "Intentra.exe").resolve()
    state = manager._read_state()
    assert state["active_version"] == OLD_VERSION
    assert state["failed_versions"] == [NEW_VERSION]
    with pytest.raises(ValueError, match="already failed"):
        manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")


def test_restart_after_unhealthy_launch_recovers_previous_version(tmp_path):
    manager, install_root, _user_data_root, previous = make_manager(tmp_path)
    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")
    target = install_root / "versions" / NEW_VERSION
    target.mkdir()
    (target / "Intentra.exe").write_bytes(b"interrupted app")
    manager.startup_selection()

    restarted_manager = UpdateRecoveryManager(
        install_root,
        tmp_path / "user-data" / "Intentra",
    )
    executable, is_pending = restarted_manager.startup_selection()

    assert executable == (previous / "Intentra.exe").resolve()
    assert is_pending is False
    assert restarted_manager._read_state()["phase"] == "rollback"


def test_update_recovery_never_modifies_user_data(tmp_path):
    manager, install_root, user_data_root, _previous = make_manager(tmp_path)
    user_database = user_data_root / "settings_cache.db"
    identity_file = user_data_root / "device_identity.json"
    user_database.write_bytes(b"sqlite user data")
    identity_file.write_bytes(b"device identity and pairing")
    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")
    target = install_root / "versions" / NEW_VERSION
    target.mkdir()
    (target / "Intentra.exe").write_bytes(b"new app")

    manager.startup_selection()
    manager.fail_pending_update()

    assert user_database.read_bytes() == b"sqlite user data"
    assert identity_file.read_bytes() == b"device identity and pairing"
    assert set(path.name for path in user_data_root.iterdir()) == {
        "settings_cache.db",
        "device_identity.json",
        "updates",
    }


def test_invalid_update_paths_are_rejected_without_touching_external_files(tmp_path):
    manager, install_root, _user_data_root, _previous = make_manager(tmp_path)
    external = tmp_path / "outside" / "keep.txt"
    external.parent.mkdir()
    external.write_text("untouched", encoding="utf-8")
    (install_root / "versions").mkdir(exist_ok=True)

    with pytest.raises(ValueError, match="location"):
        manager.resolve_executable(NEW_VERSION, "../outside")

    manager.prepare_update(NEW_VERSION, OLD_VERSION, "versions")
    state = manager._read_state()
    state["previous_location"] = str(external.parent)
    manager.state_path.write_text(json.dumps(state), encoding="utf-8")
    with pytest.raises(ValueError, match="previous location"):
        manager.fail_pending_update()

    assert external.read_text(encoding="utf-8") == "untouched"
