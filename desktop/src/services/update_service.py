from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from services.api_client import ApiClient
from services.update_recovery import UpdateRecoveryManager
from services.version import APP_VERSION

APPLICATION_ID = "27B6E3F7-42E8-4BE3-8E2E-2637A8F0C491"
RELEASE_CHANNEL = "stable"
RELEASE_CHANNELS = frozenset({"stable", "test"})
MAX_UPDATE_SIZE = 2 * 1024 * 1024 * 1024
UPDATE_TIMEOUT = httpx.Timeout(connect=10, read=60, write=10, pool=10)
MANIFEST_FIELDS = frozenset(
    {
        "schema_version",
        "application_id",
        "version",
        "channel",
        "platform",
        "package_filename",
        "download_url",
        "sha256",
        "size",
        "minimum_supported_version",
        "release_notes",
        "published_at",
    }
)
VERSION_PATTERN = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
FILENAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,123}\.exe")


@dataclass(frozen=True)
class VerifiedRelease:
    manifest: dict[str, object]
    canonical_manifest: bytes
    signature: str


@dataclass(frozen=True)
class VerifiedPackage:
    release: VerifiedRelease
    sha256: str
    size: int


def canonical_manifest_bytes(manifest: dict) -> bytes:
    try:
        return json.dumps(
            manifest,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise ValueError("Update manifest cannot be represented canonically") from exc


class UpdateService:
    def __init__(
        self,
        api_client: ApiClient,
        public_key: str,
        release_channel: str = RELEASE_CHANNEL,
        recovery_manager: UpdateRecoveryManager | None = None,
    ):
        if release_channel not in RELEASE_CHANNELS:
            raise ValueError("Update release channel must be 'stable' or 'test'")
        self.api_client = api_client
        self.public_key = public_key
        self.release_channel = release_channel
        self.recovery_manager = recovery_manager or UpdateRecoveryManager.from_runtime()
        self._verified_packages: dict[Path, VerifiedPackage] = {}

    def check_for_update(self) -> dict:
        self._load_public_key()
        self._validate_update_endpoint()
        result = self.api_client.get(
            f"/api/updates/check?current_version={APP_VERSION}"
            f"&platform=windows&channel={self.release_channel}"
        )
        if not isinstance(result, dict) or type(result.get("update_available")) is not bool:
            raise ValueError("Update check response is malformed")

        if result["update_available"] and self.public_key:
            release = self._verify_release(result.get("latest"))
            latest_version = str(release.manifest["version"])
            if self.recovery_manager.has_failed_version(latest_version):
                result.update(
                    {
                        "update_available": False,
                        "latest": None,
                        "latest_version": None,
                        "recovery_blocked_version": latest_version,
                    }
                )
            else:
                result["latest_version"] = latest_version
        return result

    def download_and_verify(self, envelope: dict) -> Path:
        release = self._verify_release(envelope)
        manifest = release.manifest
        url = str(manifest["download_url"])
        expected_hash = str(manifest["sha256"])
        expected_size = int(manifest["size"])

        destination_directory = Path(tempfile.mkdtemp(prefix="intentra-update-"))
        destination = destination_directory / str(manifest["package_filename"])
        temporary: Path | None = None
        digest = hashlib.sha256()
        total_size = 0
        verified = False
        try:
            with httpx.Client(timeout=UPDATE_TIMEOUT, follow_redirects=False) as client:
                with client.stream("GET", url, follow_redirects=False) as response:
                    response.raise_for_status()
                    content_length = response.headers.get("content-length")
                    if content_length is not None:
                        try:
                            reported_size = int(content_length)
                        except ValueError as exc:
                            raise ValueError("Update package Content-Length is invalid") from exc
                        if reported_size != expected_size:
                            raise ValueError("Update package size does not match the signed manifest")

                    with tempfile.NamedTemporaryFile(
                        mode="wb",
                        prefix=f".{destination.name}.",
                        suffix=".download",
                        dir=destination_directory,
                        delete=False,
                    ) as package:
                        temporary = Path(package.name)
                        for chunk in response.iter_bytes():
                            if not chunk:
                                continue
                            total_size += len(chunk)
                            if total_size > expected_size or total_size > MAX_UPDATE_SIZE:
                                raise ValueError("Update package exceeds the signed size")
                            digest.update(chunk)
                            package.write(chunk)

            if total_size != expected_size:
                raise ValueError("Update package is incomplete")
            actual_hash = digest.hexdigest()
            if actual_hash != expected_hash:
                raise ValueError("Update package SHA-256 digest does not match the signed manifest")

            os.replace(temporary, destination)
            temporary = None
            self._verified_packages[destination.resolve()] = VerifiedPackage(
                release=release,
                sha256=actual_hash,
                size=total_size,
            )
            verified = True
            return destination
        finally:
            if temporary is not None:
                try:
                    temporary.unlink()
                except FileNotFoundError:
                    pass
            if not verified:
                shutil.rmtree(destination_directory)

    def install(self, package_path: Path) -> None:
        if not package_path.is_file():
            raise FileNotFoundError(f"Verified update package does not exist: {package_path}")
        resolved_path = package_path.resolve()
        verified = self._verified_packages.get(resolved_path)
        if verified is None:
            raise ValueError("Only a package verified during this application session can be installed")

        release = verified.release
        canonical_manifest = canonical_manifest_bytes(release.manifest)
        if canonical_manifest != release.canonical_manifest:
            raise ValueError("Verified update manifest changed after signature verification")
        self._verify_signature(canonical_manifest, release.signature)
        self._validate_manifest(release.manifest)
        temporary_root = Path(tempfile.gettempdir()).resolve()
        if (
            resolved_path.parent.parent != temporary_root
            or not resolved_path.parent.name.startswith("intentra-update-")
        ):
            raise ValueError("Verified update package is outside its temporary staging directory")
        expected_path = resolved_path.parent / str(release.manifest["package_filename"])
        if resolved_path != expected_path:
            raise ValueError("Verified update package path does not match its signed manifest")

        digest = hashlib.sha256()
        total_size = 0
        with package_path.open("rb") as package:
            for chunk in iter(lambda: package.read(1024 * 1024), b""):
                total_size += len(chunk)
                digest.update(chunk)
        if total_size != verified.size or total_size != release.manifest["size"]:
            raise ValueError("Update package size changed after verification")
        actual_hash = digest.hexdigest()
        if actual_hash != verified.sha256 or actual_hash != release.manifest["sha256"]:
            raise ValueError("Update package changed after verification")

        import win32api
        import win32con
        import pywintypes

        previous_version, previous_location = self.recovery_manager.prepare_update(
            str(release.manifest["version"])
        )
        try:
            result = win32api.ShellExecute(
                None,
                "runas",
                str(package_path),
                (
                    f"/INTENTRAUPDATE=1 /PREVIOUSVERSION={previous_version} "
                    f"/PREVIOUSLOCATION={previous_location}"
                ),
                str(package_path.parent),
                win32con.SW_SHOWNORMAL,
            )
        except (OSError, pywintypes.error):
            self.recovery_manager.cancel_update()
            raise
        if result <= 32:
            self.recovery_manager.cancel_update()
            raise OSError(f"Windows could not launch the verified installer (ShellExecute={result})")

    def _verify_release(self, envelope: object) -> VerifiedRelease:
        if not self.public_key:
            raise RuntimeError("INTENTRA_UPDATE_PUBLIC_KEY must be configured before installing updates")
        if not isinstance(envelope, dict) or set(envelope) != {"manifest", "signature"}:
            raise ValueError("Signed update envelope is malformed")
        manifest = envelope["manifest"]
        signature = envelope["signature"]
        if not isinstance(manifest, dict) or not isinstance(signature, str):
            raise ValueError("Signed update envelope is malformed")

        canonical_manifest = canonical_manifest_bytes(manifest)
        self._verify_signature(canonical_manifest, signature)
        self._validate_manifest(manifest)
        return VerifiedRelease(dict(manifest), canonical_manifest, signature)

    def _validate_manifest(self, manifest: dict[str, object]) -> None:
        if set(manifest) != MANIFEST_FIELDS:
            raise ValueError("Update manifest fields do not match the supported schema")
        if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
            raise ValueError("Update manifest schema version is unsupported")
        if manifest["application_id"] != APPLICATION_ID:
            raise ValueError("Update manifest targets a different application")
        if manifest["channel"] != self.release_channel:
            raise ValueError("Update manifest release channel is unsupported")
        if manifest["platform"] != "windows":
            raise ValueError("Update manifest platform is unsupported")

        version = manifest["version"]
        minimum_version = manifest["minimum_supported_version"]
        if not isinstance(version, str) or VERSION_PATTERN.fullmatch(version) is None:
            raise ValueError("Update version is invalid")
        if (
            not isinstance(minimum_version, str)
            or VERSION_PATTERN.fullmatch(minimum_version) is None
        ):
            raise ValueError("Minimum supported version is invalid")
        release_version = UpdateService._version_tuple(version)
        current_version = UpdateService._version_tuple(APP_VERSION)
        minimum_supported_version = UpdateService._version_tuple(minimum_version)
        if release_version <= current_version:
            raise ValueError("Update version must be newer than the installed version")
        if current_version < minimum_supported_version:
            raise RuntimeError(
                f"Version {APP_VERSION} is below the supported upgrade floor {minimum_version}"
            )
        if minimum_supported_version > release_version:
            raise ValueError("Minimum supported version exceeds the release version")

        filename = manifest["package_filename"]
        reserved_names = {"CON", "PRN", "AUX", "NUL"}
        reserved_names.update(f"COM{index}" for index in range(1, 10))
        reserved_names.update(f"LPT{index}" for index in range(1, 10))
        if (
            not isinstance(filename, str)
            or FILENAME_PATTERN.fullmatch(filename) is None
            or ".." in filename
            or Path(filename).name != filename
            or filename.split(".", 1)[0].upper() in reserved_names
        ):
            raise ValueError("Update package filename is invalid")

        url = manifest["download_url"]
        if not isinstance(url, str):
            raise ValueError("Update package URL is invalid")
        parsed_url = urlparse(url)
        if (
            parsed_url.scheme != "https"
            or not parsed_url.hostname
            or parsed_url.username
            or parsed_url.password
            or parsed_url.fragment
        ):
            raise ValueError("Update packages must use a trusted HTTPS URL")
        try:
            parsed_url.port
        except ValueError as exc:
            raise ValueError("Update package URL port is invalid") from exc

        expected_hash = manifest["sha256"]
        if not isinstance(expected_hash, str) or re.fullmatch(r"[a-f0-9]{64}", expected_hash) is None:
            raise ValueError("Update manifest SHA-256 digest is invalid")
        size = manifest["size"]
        if type(size) is not int or size <= 0 or size > MAX_UPDATE_SIZE:
            raise ValueError("Update manifest package size is invalid")

        release_notes = manifest["release_notes"]
        if not isinstance(release_notes, str) or len(release_notes) > 20_000:
            raise ValueError("Update release notes are invalid")
        published_at = manifest["published_at"]
        if not isinstance(published_at, str):
            raise ValueError("Update publication timestamp is invalid")
        try:
            timestamp = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Update publication timestamp is invalid") from exc
        if timestamp.tzinfo is None:
            raise ValueError("Update publication timestamp must include a timezone")

    def _load_public_key(self) -> Ed25519PublicKey:
        if not self.public_key:
            raise RuntimeError(
                f"No Ed25519 update verification key is configured for the "
                f"'{self.release_channel}' channel"
            )
        try:
            public_key_bytes = base64.b64decode(self.public_key, validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError("Update public key is not valid base64") from exc
        if len(public_key_bytes) != 32:
            raise ValueError("Update public key must encode a 32-byte Ed25519 key")
        try:
            return Ed25519PublicKey.from_public_bytes(public_key_bytes)
        except ValueError as exc:
            raise ValueError("Update public key is invalid") from exc

    def _validate_update_endpoint(self) -> None:
        base_url = getattr(self.api_client, "base_url", None)
        if not isinstance(base_url, str):
            raise ValueError("Update endpoint must be configured as a trusted HTTPS URL")
        parsed_url = urlparse(base_url)
        if (
            parsed_url.scheme != "https"
            or not parsed_url.hostname
            or parsed_url.username
            or parsed_url.password
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise ValueError("Update endpoint must be configured as a trusted HTTPS URL")
        try:
            parsed_url.port
        except ValueError as exc:
            raise ValueError("Update endpoint port is invalid") from exc

    def _verify_signature(self, canonical_manifest: bytes, signature_b64: str) -> None:
        public_key = self._load_public_key()
        try:
            signature = base64.b64decode(signature_b64, validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError("Update signature is not valid base64") from exc
        try:
            public_key.verify(signature, canonical_manifest)
        except InvalidSignature as exc:
            raise ValueError("Update manifest signature verification failed") from exc

    @staticmethod
    def _version_tuple(version: str) -> tuple[int, int, int]:
        if not isinstance(version, str) or VERSION_PATTERN.fullmatch(version) is None:
            raise ValueError("Versions must use major.minor.patch format")
        return tuple(int(part) for part in version.split("."))
