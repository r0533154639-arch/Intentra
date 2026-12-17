from __future__ import annotations

import os
import shutil
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

from app.paths import intentra_user_directory


_DATABASE_NAME = "settings_cache.db"
_STAGING_DIRECTORY = ".migration-staging"


def _database_state(path: Path) -> tuple[bool, bool]:
    if not path.is_file():
        return False, False

    try:
        uri = f"{path.resolve().as_uri()}?mode=ro"
        connection = sqlite3.connect(uri, uri=True, timeout=5)
        try:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(settings)")
            }
            if integrity != ("ok",) or not {"key", "value"}.issubset(columns):
                return False, False
            row = connection.execute("SELECT EXISTS(SELECT 1 FROM settings)").fetchone()
            return True, bool(row and row[0])
        finally:
            connection.close()
    except sqlite3.Error:
        return False, False


@contextmanager
def _migration_lock(directory: Path):
    lock_path = directory / ".migration.lock"
    with lock_path.open("a+b") as lock_file:
        lock_file.seek(0, os.SEEK_END)
        if lock_file.tell() == 0:
            lock_file.write(b"\0")
            lock_file.flush()
        lock_file.seek(0)

        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _stage_database(source: Path, staged: Path) -> None:
    temporary = staged.with_name(f".{staged.name}.{uuid.uuid4().hex}.tmp")
    source_uri = f"{source.resolve().as_uri()}?mode=ro"
    source_connection = sqlite3.connect(source_uri, uri=True, timeout=5)
    target_connection = sqlite3.connect(temporary)
    try:
        source_connection.backup(target_connection)
        target_connection.commit()
    finally:
        target_connection.close()
        source_connection.close()

    if not _database_state(temporary)[0]:
        temporary.unlink(missing_ok=True)
        raise RuntimeError(f"SQLite backup validation failed for {source}")
    os.replace(temporary, staged)


def _stage_other_files(legacy_directory: Path, staging_directory: Path) -> None:
    staged_files = staging_directory / "files"
    for current, directories, filenames in os.walk(legacy_directory, followlinks=False):
        source_directory = Path(current)
        directories[:] = [
            name for name in directories
            if not (source_directory / name).is_symlink()
        ]
        for filename in filenames:
            source = source_directory / filename
            if source.is_symlink() or filename in {
                _DATABASE_NAME,
                f"{_DATABASE_NAME}-wal",
                f"{_DATABASE_NAME}-shm",
                f"{_DATABASE_NAME}-journal",
            }:
                continue

            relative_path = source.relative_to(legacy_directory)
            staged_file = staged_files / relative_path
            if staged_file.exists():
                continue

            staged_file.parent.mkdir(parents=True, exist_ok=True)
            temporary = staging_directory / f".copy-{uuid.uuid4().hex}.tmp"
            shutil.copy2(source, temporary)
            os.replace(temporary, staged_file)


def _publish_staged_files(staging_directory: Path, data_directory: Path) -> None:
    staged_files = staging_directory / "files"
    if not staged_files.exists():
        return

    for staged_file in sorted(path for path in staged_files.rglob("*") if path.is_file()):
        destination = data_directory / staged_file.relative_to(staged_files)
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(staged_file, destination)
        except FileExistsError:
            continue


def _preserve_existing_database(database_path: Path) -> None:
    if not database_path.exists():
        return
    if not database_path.is_file() or database_path.is_symlink():
        raise RuntimeError(
            f"Cannot migrate Intentra data because {database_path} is not a regular file"
        )

    backup_path = database_path.with_name(
        f"{database_path.name}.preserved-{uuid.uuid4().hex}"
    )
    os.replace(database_path, backup_path)


def migrate_legacy_user_data(
    data_directory: str | Path | None = None,
    legacy_directory: str | Path | None = None,
) -> bool:
    """Safely migrate the old per-user cache without deleting the legacy copy."""
    destination = Path(data_directory or intentra_user_directory()).resolve()
    legacy = Path(legacy_directory or (Path.home() / ".intentra")).resolve()
    destination.mkdir(parents=True, exist_ok=True)

    with _migration_lock(destination):
        database_path = destination / _DATABASE_NAME
        destination_valid, destination_has_data = _database_state(database_path)
        if destination_valid and destination_has_data:
            return False

        staging = destination / _STAGING_DIRECTORY
        staged_database = staging / _DATABASE_NAME
        if not legacy.exists() and not staging.exists():
            if database_path.exists() and not destination_valid:
                raise RuntimeError(
                    f"Intentra's user database is invalid and no legacy copy is available: {database_path}"
                )
            return False

        staging.mkdir(parents=True, exist_ok=True)
        staged_valid, _ = _database_state(staged_database)
        if staged_database.exists() and not staged_valid:
            raise RuntimeError(
                f"Interrupted Intentra data migration has an invalid staged database: {staged_database}"
            )

        legacy_database = legacy / _DATABASE_NAME
        legacy_database_valid = False
        if legacy_database.exists():
            legacy_database_valid, _ = _database_state(legacy_database)
            if not legacy_database_valid and not staged_valid:
                raise RuntimeError(
                    f"Legacy Intentra database is invalid and was left untouched: {legacy_database}"
                )

        if legacy.exists():
            _stage_other_files(legacy, staging)
            if legacy_database_valid and not staged_valid:
                _stage_database(legacy_database, staged_database)
                staged_valid = True
        elif not staged_valid:
            if database_path.exists() and not destination_valid:
                raise RuntimeError(
                    f"Intentra's user database is invalid and no legacy copy is available: {database_path}"
                )
            return False

        _publish_staged_files(staging, destination)

        if staged_valid:
            if _database_state(database_path) == (True, True):
                return False
            _preserve_existing_database(database_path)
            try:
                os.link(staged_database, database_path)
            except FileExistsError:
                if _database_state(database_path) != (True, True):
                    raise
            except OSError as exc:
                raise RuntimeError(
                    f"Could not safely publish the migrated SQLite database to {database_path}"
                ) from exc

        shutil.rmtree(staging)
        return True
