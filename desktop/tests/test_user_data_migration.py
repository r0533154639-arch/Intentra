import json
import sqlite3
from pathlib import Path

import pytest

from storage import user_data_migration
from storage import settings_cache
from storage.user_data_migration import migrate_legacy_user_data


def create_database(path, identity, settings):
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        connection.executemany(
            "INSERT INTO settings(key, value) VALUES (?, ?)",
            [
                ("device_identity", json.dumps(identity)),
                ("user_settings", json.dumps(settings)),
            ],
        )


def read_database_values(path):
    with sqlite3.connect(path) as connection:
        return dict(connection.execute("SELECT key, value FROM settings"))


def test_migration_uses_sqlite_backup_and_keeps_legacy_files(tmp_path):
    legacy = tmp_path / "profile" / ".intentra"
    destination = tmp_path / "local" / "Intentra"
    identity = {
        "installation_id": "existing-installation",
        "protected_device_key": "existing-protected-key",
    }
    settings = {"user_id": "existing-user"}
    legacy_db = legacy / "settings_cache.db"
    create_database(legacy_db, identity, settings)
    (legacy / "preferences.json").write_text('{"theme":"dark"}', encoding="utf-8")

    assert migrate_legacy_user_data(destination, legacy)

    values = read_database_values(destination / "settings_cache.db")
    assert json.loads(values["device_identity"]) == identity
    assert json.loads(values["user_settings"]) == settings
    assert (destination / "preferences.json").read_text(encoding="utf-8") == (
        '{"theme":"dark"}'
    )
    assert legacy_db.is_file()
    assert (legacy / "preferences.json").is_file()


def test_default_settings_cache_migrates_before_opening_database(
    tmp_path, monkeypatch
):
    profile = tmp_path / "profile"
    legacy = profile / ".intentra"
    destination = tmp_path / "local" / "Intentra"
    identity = {"installation_id": "existing-installation"}
    create_database(legacy / "settings_cache.db", identity, {"user_id": "account"})
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: profile))
    monkeypatch.setattr(
        settings_cache, "intentra_user_directory", lambda: destination
    )

    cache = settings_cache.SettingsCache()
    try:
        assert json.loads(cache.get("device_identity")) == identity
        assert json.loads(cache.get("user_settings")) == {"user_id": "account"}
    finally:
        cache.close()


def test_existing_destination_data_is_never_replaced(tmp_path):
    legacy = tmp_path / "profile" / ".intentra"
    destination = tmp_path / "local" / "Intentra"
    create_database(legacy / "settings_cache.db", {"id": "old"}, {"version": 1})
    create_database(
        destination / "settings_cache.db",
        {"id": "current"},
        {"version": 2},
    )

    assert not migrate_legacy_user_data(destination, legacy)
    values = read_database_values(destination / "settings_cache.db")
    assert json.loads(values["device_identity"]) == {"id": "current"}
    assert json.loads(values["user_settings"]) == {"version": 2}


def test_interrupted_migration_resumes_from_staged_backup(tmp_path, monkeypatch):
    legacy = tmp_path / "profile" / ".intentra"
    destination = tmp_path / "local" / "Intentra"
    identity = {"installation_id": "original-installation"}
    create_database(legacy / "settings_cache.db", identity, {"user_id": "account"})
    (legacy / "extra.dat").write_bytes(b"preserve me")

    def interrupt_before_publish(*_args):
        raise OSError("simulated interruption")

    monkeypatch.setattr(
        user_data_migration, "_publish_staged_files", interrupt_before_publish
    )
    with pytest.raises(OSError, match="simulated interruption"):
        migrate_legacy_user_data(destination, legacy)

    monkeypatch.undo()
    assert not (destination / "settings_cache.db").exists()
    assert migrate_legacy_user_data(destination, legacy)
    values = read_database_values(destination / "settings_cache.db")
    assert json.loads(values["device_identity"]) == identity
    assert (destination / "extra.dat").read_bytes() == b"preserve me"
    assert (legacy / "settings_cache.db").is_file()


def test_invalid_destination_database_is_preserved_before_migration(tmp_path):
    legacy = tmp_path / "profile" / ".intentra"
    destination = tmp_path / "local" / "Intentra"
    create_database(
        legacy / "settings_cache.db",
        {"installation_id": "old-installation"},
        {"user_id": "account"},
    )
    destination.mkdir(parents=True)
    (destination / "settings_cache.db").write_bytes(b"not a database")

    assert migrate_legacy_user_data(destination, legacy)
    assert read_database_values(destination / "settings_cache.db")["device_identity"]
    preserved = list(destination.glob("settings_cache.db.preserved-*"))
    assert len(preserved) == 1
    assert preserved[0].read_bytes() == b"not a database"
