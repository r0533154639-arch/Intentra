import base64
import importlib
import importlib.util
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
import pytest

from app.services.update_service import UpdateService
from scripts.publish_release import (
    APPLICATION_ID,
    canonical_manifest_bytes,
    create_release_document,
)

DESKTOP_SOURCE = Path(__file__).resolve().parents[2] / "desktop" / "src"
sys.path.insert(0, str(DESKTOP_SOURCE))
desktop_paths_spec = importlib.util.spec_from_file_location(
    "app.paths",
    DESKTOP_SOURCE / "app" / "paths.py",
)
if desktop_paths_spec is None or desktop_paths_spec.loader is None:
    raise ImportError("Could not load the desktop app paths module")
desktop_paths_module = importlib.util.module_from_spec(desktop_paths_spec)
sys.modules["app.paths"] = desktop_paths_module
desktop_paths_spec.loader.exec_module(desktop_paths_module)
desktop_canonical_manifest_bytes = importlib.import_module(
    "services.update_service"
).canonical_manifest_bytes


class FakeCollection:
    def __init__(self, release):
        self.release = release
        self.query = None

    def find_one(self, query, sort):
        self.query = query
        return self.release


def test_publisher_signs_canonical_complete_manifest_and_update_api_returns_envelope(
    tmp_path,
):
    private_key = Ed25519PrivateKey.generate()
    package_path = tmp_path / "Intentra-Setup.exe"
    package_path.write_bytes(b"test installer")
    record = create_release_document(
        package_path=package_path,
        version="1.1.0",
        platform="windows",
        download_url="https://updates.example.com/releases/Intentra-Setup.exe",
        release_notes="Test release",
        minimum_supported_version="1.0.0",
        signing_key=private_key,
    )

    manifest = record["manifest"]
    signature = base64.b64decode(record["signature"], validate=True)
    canonical = canonical_manifest_bytes(manifest)
    assert canonical == desktop_canonical_manifest_bytes(manifest)
    public_key_bytes = private_key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    Ed25519PublicKey.from_public_bytes(public_key_bytes).verify(
        signature, desktop_canonical_manifest_bytes(manifest)
    )

    assert manifest["application_id"] == APPLICATION_ID
    assert manifest["package_filename"] == package_path.name
    assert manifest["size"] == len(b"test installer")
    assert set(manifest) == {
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

    collection = FakeCollection(record)
    service = object.__new__(UpdateService)
    service.releases = collection
    response = service.check("1.0.0")

    assert collection.query == {
        "platform": "windows",
        "channel": "stable",
        "manifest.schema_version": 1,
        "manifest.application_id": APPLICATION_ID,
    }
    assert response == {
        "update_available": True,
        "latest": {"manifest": manifest, "signature": record["signature"]},
    }


def test_publisher_rejects_unsafe_filename_and_non_https_url(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    package_path = tmp_path / "..outside.exe"
    package_path.write_bytes(b"test installer")

    with pytest.raises(ValueError, match="filename"):
        create_release_document(
            package_path=package_path,
            version="1.1.0",
            platform="windows",
            download_url="https://updates.example.com/releases/outside.exe",
            release_notes="Test release",
            minimum_supported_version="1.0.0",
            signing_key=private_key,
        )


def test_test_releases_are_published_and_queried_only_on_test_channel(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    package_path = tmp_path / "Intentra-Setup.exe"
    package_path.write_bytes(b"test installer")
    record = create_release_document(
        package_path=package_path,
        version="1.1.0",
        platform="windows",
        download_url="https://updates.example.com/releases/Intentra-Setup.exe",
        release_notes="Test channel release",
        minimum_supported_version="1.0.0",
        signing_key=private_key,
        channel="test",
    )
    collection = FakeCollection(record)
    service = object.__new__(UpdateService)
    service.releases = collection

    response = service.check("1.0.0", channel="test")

    assert collection.query["channel"] == "test"
    assert response["latest"]["manifest"]["channel"] == "test"

    empty_service = object.__new__(UpdateService)
    empty_service.releases = FakeCollection(None)
    assert empty_service.check("1.0.0", channel="test") == {
        "update_available": False,
        "latest": None,
    }

    package_path = tmp_path / "Intentra-Setup.exe"
    package_path.write_bytes(b"test installer")
    with pytest.raises(ValueError, match="HTTPS"):
        create_release_document(
            package_path=package_path,
            version="1.1.0",
            platform="windows",
            download_url="http://updates.example.com/releases/Intentra-Setup.exe",
            release_notes="Test release",
            minimum_supported_version="1.0.0",
            signing_key=private_key,
        )


def test_update_check_compares_semantic_version_components_numerically(tmp_path):
    private_key = Ed25519PrivateKey.generate()
    package_path = tmp_path / "Intentra-Setup.exe"
    package_path.write_bytes(b"test installer")
    release = create_release_document(
        package_path=package_path,
        version="1.10.0",
        platform="windows",
        download_url="https://updates.example.com/releases/Intentra-Setup.exe",
        release_notes="Numeric version comparison",
        minimum_supported_version="1.0.0",
        signing_key=private_key,
    )
    service = object.__new__(UpdateService)
    service.releases = FakeCollection(release)

    assert service.check("1.9.9")["update_available"] is True
    assert service.check("1.10.0")["update_available"] is False
