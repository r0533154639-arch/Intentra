from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

from app.paths import intentra_user_directory
from services.version import APP_VERSION


VERSION_PATTERN = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
STATE_FIELDS = frozenset(
    {
        "schema_version",
        "active_version",
        "active_location",
        "last_known_good_version",
        "last_known_good_location",
        "pending_version",
        "previous_version",
        "previous_location",
        "phase",
        "failed_versions",
    }
)
LOCATIONS = frozenset({"legacy", "versions"})
PHASES = frozenset({"healthy", "installing", "launching", "rollback"})


def version_tuple(version: str) -> tuple[int, int, int]:
    if not isinstance(version, str) or VERSION_PATTERN.fullmatch(version) is None:
        raise ValueError("Update version must use major.minor.patch format")
    return tuple(int(part) for part in version.split("."))


class UpdateRecoveryManager:
    def __init__(
        self,
        install_root: Path,
        user_data_root: Path | None = None,
    ) -> None:
        self.install_root = install_root.resolve()
        if not self.install_root.is_dir():
            raise ValueError("Intentra installation root must be an existing directory")

        self.versions_root = self.install_root / "versions"
        requested_user_data_root = user_data_root or intentra_user_directory()
        resolved_user_data_root = requested_user_data_root.resolve()
        if (
            requested_user_data_root.name != "Intentra"
            or resolved_user_data_root.name != "Intentra"
            or resolved_user_data_root.parent != requested_user_data_root.parent.resolve()
        ):
            raise ValueError("Update recovery state must remain in Intentra's user-data directory")
        self.user_data_root = resolved_user_data_root
        self.state_directory = self.user_data_root / "updates"
        self.state_path = self.state_directory / "rollback-state.json"
        self._validate_state_paths()

    @classmethod
    def from_runtime(cls) -> UpdateRecoveryManager:
        executable = Path(sys.executable).resolve()
        if executable.parent.parent.name.lower() == "versions":
            install_root = executable.parent.parent.parent
        else:
            install_root = executable.parent
        return cls(install_root)

    def prepare_update(
        self,
        target_version: str,
        current_version: str = APP_VERSION,
        current_location: str | None = None,
    ) -> tuple[str, str]:
        target_parts = version_tuple(target_version)
        current_location = current_location or self._runtime_location()
        version_tuple(current_version)
        if target_parts <= version_tuple(current_version):
            raise ValueError("Update version must be newer than the running version")

        state = self._read_state()
        if state is None:
            state = self._new_state(current_version, current_location)
        if state["phase"] in {"installing", "launching"}:
            raise RuntimeError("Another update is already pending recovery")
        if target_version in state["failed_versions"]:
            raise ValueError("This release already failed health validation and will not be retried")
        if (self.versions_root / target_version).exists():
            raise ValueError("Refusing to overwrite an existing Intentra version directory")

        self.resolve_executable(current_version, current_location)
        state.update(
            {
                "active_version": current_version,
                "active_location": current_location,
                "last_known_good_version": current_version,
                "last_known_good_location": current_location,
                "pending_version": target_version,
                "previous_version": current_version,
                "previous_location": current_location,
                "phase": "installing",
            }
        )
        self._write_state(state)
        return current_version, current_location

    def cancel_update(self) -> None:
        state = self._read_state()
        if state is None or state["phase"] != "installing":
            return
        state.update(
            {
                "active_version": state["previous_version"],
                "active_location": state["previous_location"],
                "pending_version": None,
                "phase": "healthy",
            }
        )
        self._write_state(state)

    def has_failed_version(self, version: str) -> bool:
        version_tuple(version)
        state = self._read_state()
        return state is not None and version in state["failed_versions"]

    def reconcile_runtime_start(
        self,
        running_version: str = APP_VERSION,
        running_location: str | None = None,
    ) -> None:
        version_tuple(running_version)
        running_location = running_location or self._runtime_location()
        state = self._read_state()
        if state is None:
            return

        if state["phase"] == "installing":
            if (
                running_version == state["previous_version"]
                and running_location == state["previous_location"]
            ):
                self.cancel_update()
            elif running_version == state["pending_version"] and running_location == "versions":
                state["phase"] = "launching"
                self._write_state(state)
            return

        if (
            state["phase"] == "launching"
            and running_version == state["previous_version"]
            and running_location == state["previous_location"]
        ):
            self._fail_pending_update(state)

    def startup_selection(self, default_version: str = APP_VERSION) -> tuple[Path, bool]:
        state = self._read_state()
        if state is None:
            has_versioned_app = self._version_executable_exists(default_version)
            has_legacy_app = self._legacy_executable_exists()
            if has_versioned_app and has_legacy_app:
                state = self._new_state("0.0.0", "legacy")
                state.update(
                    {
                        "pending_version": default_version,
                        "previous_version": "0.0.0",
                        "previous_location": "legacy",
                        "phase": "launching",
                    }
                )
                self._write_state(state)
                return self.resolve_executable(default_version, "versions"), True
            location = "versions" if has_versioned_app else "legacy"
            state = self._new_state(default_version, location)
            self._write_state(state)
            return self.resolve_executable(default_version, location), False

        if state["phase"] == "launching":
            self._fail_pending_update(state)
            state = self._read_state()
            if state is None:
                raise RuntimeError("Update recovery state disappeared")
            return self._select_active_executable(state), False

        if state["phase"] == "installing":
            target_version = state["pending_version"]
            if target_version is None:
                self._fail_pending_update(state)
            else:
                try:
                    executable = self.resolve_executable(target_version, "versions")
                except (FileNotFoundError, ValueError):
                    self._fail_pending_update(state)
                else:
                    state["phase"] = "launching"
                    self._write_state(state)
                    return executable, True
            state = self._read_state()
            if state is None:
                raise RuntimeError("Update recovery state disappeared")

        return self._select_active_executable(state), False

    def mark_healthy(self, version: str) -> bool:
        state = self._read_state()
        if (
            state is None
            or state["phase"] != "launching"
            or state["pending_version"] != version
        ):
            return False
        self.resolve_executable(version, "versions")
        state.update(
            {
                "active_version": version,
                "active_location": "versions",
                "last_known_good_version": version,
                "last_known_good_location": "versions",
                "pending_version": None,
                "phase": "healthy",
            }
        )
        self._write_state(state)
        return True

    def fail_pending_update(self) -> Path:
        state = self._read_state()
        if state is None or state["phase"] not in {"installing", "launching"}:
            raise RuntimeError("There is no pending update to roll back")
        self._fail_pending_update(state)
        recovered = self._read_state()
        if recovered is None:
            raise RuntimeError("Update recovery state disappeared")
        return self.resolve_executable(
            recovered["active_version"],
            recovered["active_location"],
        )

    def resolve_executable(self, version: str, location: str) -> Path:
        version_tuple(version)
        if not isinstance(location, str) or location not in LOCATIONS:
            raise ValueError("Update recovery location is invalid")

        if location == "legacy":
            executable = self.install_root / "Intentra.exe"
            try:
                resolved = executable.resolve(strict=True)
            except (OSError, RuntimeError) as exc:
                raise ValueError("Legacy Intentra executable is unavailable or has an invalid path") from exc
            if resolved.parent != self.install_root or not resolved.is_file():
                raise ValueError("Legacy Intentra executable is outside the installation directory")
            return resolved

        try:
            versions_root = self.versions_root.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ValueError("Intentra versions directory is unavailable or has an invalid path") from exc
        if versions_root.parent != self.install_root or not versions_root.is_dir():
            raise ValueError("Intentra versions directory is outside the installation directory")
        version_directory = versions_root / version
        try:
            resolved_directory = version_directory.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ValueError("Intentra version directory is unavailable or has an invalid path") from exc
        if resolved_directory.parent != versions_root or not resolved_directory.is_dir():
            raise ValueError("Intentra version path is outside the managed versions directory")
        executable = resolved_directory / "Intentra.exe"
        try:
            resolved_executable = executable.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ValueError("Intentra executable is unavailable or has an invalid path") from exc
        if resolved_executable.parent != resolved_directory or not resolved_executable.is_file():
            raise ValueError("Intentra executable is outside its managed version directory")
        return resolved_executable

    def _runtime_location(self) -> str:
        executable = Path(sys.executable).resolve()
        if (
            executable.parent.parent == self.install_root / "versions"
            and executable.parent.name == APP_VERSION
        ):
            return "versions"
        return "legacy"

    def _version_executable_exists(self, version: str) -> bool:
        try:
            self.resolve_executable(version, "versions")
        except (FileNotFoundError, ValueError):
            return False
        return True

    def _legacy_executable_exists(self) -> bool:
        executable = self.install_root / "Intentra.exe"
        try:
            resolved = executable.resolve(strict=True)
        except (OSError, RuntimeError):
            return False
        return resolved.parent == self.install_root and resolved.is_file()

    def _new_state(self, version: str, location: str) -> dict[str, object]:
        version_tuple(version)
        if not isinstance(location, str) or location not in LOCATIONS:
            raise ValueError("Update recovery location is invalid")
        return {
            "schema_version": 1,
            "active_version": version,
            "active_location": location,
            "last_known_good_version": version,
            "last_known_good_location": location,
            "pending_version": None,
            "previous_version": None,
            "previous_location": None,
            "phase": "healthy",
            "failed_versions": [],
        }

    def _fail_pending_update(self, state: dict[str, object]) -> None:
        target_version = state["pending_version"]
        previous_version = state["previous_version"]
        previous_location = state["previous_location"]
        if not isinstance(previous_version, str) or previous_location not in LOCATIONS:
            raise ValueError("Update rollback target is invalid")
        self.resolve_executable(previous_version, previous_location)

        failed_versions = list(state["failed_versions"])
        if isinstance(target_version, str) and target_version not in failed_versions:
            failed_versions.append(target_version)
        state.update(
            {
                "active_version": previous_version,
                "active_location": previous_location,
                "last_known_good_version": previous_version,
                "last_known_good_location": previous_location,
                "pending_version": None,
                "phase": "rollback",
                "failed_versions": failed_versions[-20:],
            }
        )
        self._write_state(state)

    def _recover_missing_active_version(self, state: dict[str, object]) -> Path:
        previous_version = state["previous_version"]
        previous_location = state["previous_location"]
        if (
            not isinstance(previous_version, str)
            or not isinstance(previous_location, str)
            or previous_version == state["active_version"]
        ):
            raise RuntimeError("The active Intentra version is unavailable and has no safe fallback")
        try:
            fallback = self.resolve_executable(previous_version, previous_location)
        except (FileNotFoundError, ValueError) as exc:
            raise RuntimeError(
                "The active Intentra version and its previous known-good version are unavailable"
            ) from exc

        failed_versions = list(state["failed_versions"])
        active_version = state["active_version"]
        if active_version not in failed_versions:
            failed_versions.append(active_version)
        state.update(
            {
                "active_version": previous_version,
                "active_location": previous_location,
                "last_known_good_version": previous_version,
                "last_known_good_location": previous_location,
                "pending_version": None,
                "phase": "rollback",
                "failed_versions": failed_versions[-20:],
            }
        )
        self._write_state(state)
        return fallback

    def _select_active_executable(self, state: dict[str, object]) -> Path:
        try:
            return self.resolve_executable(
                state["active_version"],
                state["active_location"],
            )
        except (FileNotFoundError, ValueError):
            return self._recover_missing_active_version(state)

    def _validate_state_paths(self) -> None:
        user_data_root = self.user_data_root.resolve()
        state_directory = self.state_directory.resolve()
        if state_directory.parent != user_data_root or state_directory.name != "updates":
            raise ValueError("Update state directory must be Intentra's managed updates directory")
        if self.state_path.exists():
            resolved_state_path = self.state_path.resolve(strict=True)
            if resolved_state_path.parent != state_directory or not resolved_state_path.is_file():
                raise ValueError("Update state file must remain inside the managed updates directory")

    def _read_state(self) -> dict[str, object] | None:
        self._validate_state_paths()
        if not self.state_path.exists():
            return None
        try:
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError("Intentra update recovery state is unreadable") from exc
        if not isinstance(state, dict) or set(state) != STATE_FIELDS:
            raise ValueError("Intentra update recovery state has an unsupported schema")
        if type(state["schema_version"]) is not int or state["schema_version"] != 1:
            raise ValueError("Intentra update recovery state version is unsupported")
        for field in (
            "active_version",
            "last_known_good_version",
        ):
            if not isinstance(state[field], str):
                raise ValueError("Intentra update recovery state contains an invalid version")
            version_tuple(state[field])
        for field in ("active_location", "last_known_good_location"):
            if not isinstance(state[field], str) or state[field] not in LOCATIONS:
                raise ValueError("Intentra update recovery state contains an invalid location")
        for field in ("pending_version", "previous_version"):
            if state[field] is not None:
                if not isinstance(state[field], str):
                    raise ValueError("Intentra update recovery state contains an invalid version")
                version_tuple(state[field])
        if state["previous_location"] is not None and (
            not isinstance(state["previous_location"], str)
            or state["previous_location"] not in LOCATIONS
        ):
            raise ValueError("Intentra update recovery state contains an invalid previous location")
        if not isinstance(state["phase"], str) or state["phase"] not in PHASES:
            raise ValueError("Intentra update recovery state contains an invalid phase")
        if not isinstance(state["failed_versions"], list) or len(state["failed_versions"]) > 20:
            raise ValueError("Intentra update recovery state contains invalid failure history")
        for version in state["failed_versions"]:
            if not isinstance(version, str):
                raise ValueError("Intentra update recovery state contains an invalid failed version")
            version_tuple(version)
        return state

    def _write_state(self, state: dict[str, object]) -> None:
        self._validate_state_paths()
        self.state_directory.mkdir(parents=True, exist_ok=True)
        self._validate_state_paths()
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                prefix=".rollback-state.",
                suffix=".tmp",
                dir=self.state_directory,
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                json.dump(state, temporary, sort_keys=True, separators=(",", ":"))
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_path, self.state_path)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()
