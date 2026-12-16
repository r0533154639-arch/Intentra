import base64
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import services.update_service as update_module
from services.update_service import (
    APPLICATION_ID,
    UpdateService,
    VerifiedPackage,
    canonical_manifest_bytes,
)
from services.update_recovery import UpdateRecoveryManager


PACKAGE = b"test installer package"
PACKAGE_URL = "https://updates.example.com/releases/Intentra-Setup.exe"


class FakeApiClient:
    def __init__(self, response):
        self.response = response
        self.base_url = "https://api.example.com"
        self.requests = []

    def get(self, path):
        self.requests.append(path)
        return self.response


def signed_release(*, omit_fields=(), **overrides):
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    release_channel = overrides.get("channel", "stable")
    manifest = {
        "schema_version": 1,
        "application_id": APPLICATION_ID,
        "version": "1.1.0",
        "channel": release_channel,
        "platform": "windows",
        "package_filename": "Intentra-Setup.exe",
        "download_url": PACKAGE_URL,
        "sha256": hashlib.sha256(PACKAGE).hexdigest(),
        "size": len(PACKAGE),
        "minimum_supported_version": "1.0.0",
        "release_notes": "Test release",
        "published_at": datetime.now(timezone.utc).isoformat(),
    }
    manifest.update(overrides)
    for field in omit_fields:
        manifest.pop(field)
    signature = base64.b64encode(
        private_key.sign(canonical_manifest_bytes(manifest))
    ).decode("ascii")
    key = base64.b64encode(public_key).decode("ascii")
    return UpdateService(FakeApiClient({}), key, release_channel), {
        "manifest": manifest,
        "signature": signature,
    }


def test_valid_signature_verifies_canonical_manifest():
    service, envelope = signed_release()

    release = service._verify_release(envelope)

    assert release.manifest["application_id"] == APPLICATION_ID
    assert release.manifest["package_filename"] == "Intentra-Setup.exe"


def test_stable_update_check_refuses_missing_key_before_request():
    api_client = FakeApiClient({"update_available": True, "latest": {}})
    service = UpdateService(api_client, "", "stable")

    with pytest.raises(RuntimeError, match="No Ed25519 update verification key"):
        service.check_for_update()

    assert api_client.requests == []


@pytest.mark.parametrize(
    "public_key",
    ["not-base64", base64.b64encode(b"\x00" * 31).decode("ascii")],
)
def test_invalid_public_key_fails_before_request(public_key):
    api_client = FakeApiClient({"update_available": True, "latest": {}})
    service = UpdateService(api_client, public_key, "stable")

    with pytest.raises(ValueError, match="public key"):
        service.check_for_update()

    assert api_client.requests == []


def test_update_check_rejects_non_https_endpoint_before_request():
    api_client = FakeApiClient({"update_available": False, "latest": None})
    api_client.base_url = "http://api.example.com"
    service = UpdateService(
        api_client,
        base64.b64encode(b"\x01" * 32).decode("ascii"),
        "stable",
    )

    with pytest.raises(ValueError, match="trusted HTTPS"):
        service.check_for_update()

    assert api_client.requests == []


def test_update_check_surfaces_network_failures():
    api_client = FakeApiClient({"update_available": False, "latest": None})

    def fail_request(_path):
        raise httpx.ConnectError("update endpoint is unavailable")

    api_client.get = fail_request
    service = UpdateService(
        api_client,
        base64.b64encode(b"\x01" * 32).decode("ascii"),
        "stable",
    )

    with pytest.raises(httpx.ConnectError, match="unavailable"):
        service.check_for_update()


def test_test_channel_is_not_accepted_by_stable_client():
    test_service, envelope = signed_release(channel="test")
    production_service = UpdateService(
        FakeApiClient({}), test_service.public_key, "stable"
    )

    with pytest.raises(ValueError, match="channel"):
        production_service._verify_release(envelope)


def test_invalid_signature_is_rejected():
    service, envelope = signed_release()
    envelope["signature"] = base64.b64encode(b"\x00" * 64).decode("ascii")

    with pytest.raises(ValueError, match="signature"):
        service._verify_release(envelope)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("version", "1.2.0"),
        ("download_url", "https://attacker.example/Intentra-Setup.exe"),
        ("sha256", "0" * 64),
        ("package_filename", "Replacement-Setup.exe"),
    ],
)
def test_manifest_field_modification_invalidates_signature(field, value):
    service, envelope = signed_release()
    envelope["manifest"][field] = value

    with pytest.raises(ValueError, match="signature"):
        service._verify_release(envelope)


@pytest.mark.parametrize(
    "envelope",
    [
        {},
        {"manifest": None, "signature": "invalid"},
        {"manifest": {}, "signature": "invalid", "extra": True},
    ],
)
def test_malformed_manifest_envelope_is_rejected(envelope):
    service, _ = signed_release()

    with pytest.raises(ValueError, match="malformed"):
        service._verify_release(envelope)


def test_unsigned_stable_release_is_rejected():
    service, envelope = signed_release()
    envelope.pop("signature")

    with pytest.raises(ValueError, match="malformed"):
        service.download_and_verify(envelope)


def test_signed_manifest_missing_required_field_is_rejected():
    service, envelope = signed_release(omit_fields=("release_notes",))

    with pytest.raises(ValueError, match="schema"):
        service._verify_release(envelope)


def test_signed_downgrade_attempt_is_rejected():
    service, envelope = signed_release(version="0.9.9")

    with pytest.raises(ValueError, match="newer"):
        service._verify_release(envelope)


def test_signed_manifest_for_another_application_is_rejected():
    service, envelope = signed_release(application_id="00000000-0000-0000-0000-000000000000")

    with pytest.raises(ValueError, match="different application"):
        service._verify_release(envelope)


def test_signed_path_traversal_filename_is_rejected():
    service, envelope = signed_release(package_filename="../Intentra-Setup.exe")

    with pytest.raises(ValueError, match="filename"):
        service._verify_release(envelope)


def test_signed_non_https_url_is_rejected():
    service, envelope = signed_release(download_url="http://updates.example.com/Intentra-Setup.exe")

    with pytest.raises(ValueError, match="HTTPS"):
        service._verify_release(envelope)


def test_update_check_exposes_version_only_after_signature_verification():
    service, envelope = signed_release()
    service.api_client.response = {
        "update_available": True,
        "latest": envelope,
    }

    result = service.check_for_update()

    assert result["latest_version"] == "1.1.0"
    assert service.api_client.requests == [
        "/api/updates/check?current_version=1.0.0&platform=windows&channel=stable"
    ]


def test_update_check_rejects_bad_signature_before_exposing_version():
    service, envelope = signed_release()
    envelope["manifest"]["version"] = "9.9.9"
    service.api_client.response = {
        "update_available": True,
        "latest": envelope,
    }

    with pytest.raises(ValueError, match="signature"):
        service.check_for_update()


def test_update_check_suppresses_previously_failed_release(tmp_path):
    service, envelope = signed_release()
    install_root = tmp_path / "install"
    install_root.mkdir()
    (install_root / "Intentra.exe").write_bytes(b"known-good app")
    recovery_manager = UpdateRecoveryManager(
        install_root,
        tmp_path / "user-data" / "Intentra",
    )
    recovery_manager.prepare_update("1.1.0", "1.0.0", "legacy")
    recovery_manager.fail_pending_update()
    service.recovery_manager = recovery_manager
    service.api_client.response = {
        "update_available": True,
        "latest": envelope,
    }

    result = service.check_for_update()

    assert result["update_available"] is False
    assert result["latest"] is None
    assert result["recovery_blocked_version"] == "1.1.0"
    assert service.api_client.requests == [
        "/api/updates/check?current_version=1.0.0&platform=windows&channel=stable"
    ]


def test_download_verifies_package_hash_and_size_before_publishing(
    tmp_path, monkeypatch
):
    service, envelope = signed_release()
    temporary_root = tmp_path / "temporary"
    temporary_root.mkdir()
    user_data = tmp_path / "local-app-data" / "Intentra" / "settings_cache.db"
    user_data.parent.mkdir(parents=True)
    user_data.write_bytes(b"existing user settings")
    monkeypatch.setattr(update_module.tempfile, "tempdir", str(temporary_root))
    real_client = httpx.Client
    monkeypatch.setattr(
        update_module.httpx,
        "Client",
        lambda **kwargs: real_client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, content=PACKAGE)
            ),
            **kwargs,
        ),
    )

    package_path = service.download_and_verify(envelope)

    assert package_path.name == "Intentra-Setup.exe"
    assert package_path.read_bytes() == PACKAGE
    assert package_path.parent.parent == temporary_root
    assert package_path.parent.name.startswith("intentra-update-")
    assert list(package_path.parent.iterdir()) == [package_path]
    assert user_data.read_bytes() == b"existing user settings"


def test_package_mismatch_preserves_user_data_and_cleans_temp(
    tmp_path, monkeypatch
):
    service, envelope = signed_release()
    temporary_root = tmp_path / "temporary"
    temporary_root.mkdir()
    user_data = tmp_path / "local-app-data" / "Intentra" / "settings_cache.db"
    user_data.parent.mkdir(parents=True)
    user_data.write_bytes(b"existing user settings")
    monkeypatch.setattr(update_module.tempfile, "tempdir", str(temporary_root))
    wrong_package = b"X" * len(PACKAGE)
    real_client = httpx.Client
    monkeypatch.setattr(
        update_module.httpx,
        "Client",
        lambda **kwargs: real_client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, content=wrong_package)
            ),
            **kwargs,
        ),
    )

    with pytest.raises(ValueError, match="SHA-256"):
        service.download_and_verify(envelope)

    assert user_data.read_bytes() == b"existing user settings"
    assert list(temporary_root.iterdir()) == []


def test_interrupted_download_cleans_temporary_directory(tmp_path, monkeypatch):
    service, envelope = signed_release()
    temporary_root = tmp_path / "temporary"
    temporary_root.mkdir()
    monkeypatch.setattr(update_module.tempfile, "tempdir", str(temporary_root))

    class InterruptedStream(httpx.SyncByteStream):
        def __iter__(self):
            yield PACKAGE[:5]
            raise httpx.ReadError("connection interrupted")

        def close(self):
            pass

    real_client = httpx.Client
    monkeypatch.setattr(
        update_module.httpx,
        "Client",
        lambda **kwargs: real_client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    headers={"content-length": str(len(PACKAGE))},
                    stream=InterruptedStream(),
                )
            ),
            **kwargs,
        ),
    )

    with pytest.raises(httpx.ReadError, match="interrupted"):
        service.download_and_verify(envelope)

    assert list(temporary_root.iterdir()) == []


def test_unexpected_redirect_is_not_followed_and_temp_files_are_removed(
    tmp_path, monkeypatch
):
    service, envelope = signed_release()
    temporary_root = tmp_path / "temporary"
    temporary_root.mkdir()
    monkeypatch.setattr(update_module.tempfile, "tempdir", str(temporary_root))
    real_client = httpx.Client
    monkeypatch.setattr(
        update_module.httpx,
        "Client",
        lambda **kwargs: real_client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    302,
                    headers={"location": "https://attacker.example/payload.exe"},
                    request=request,
                )
            ),
            **kwargs,
        ),
    )

    with pytest.raises(httpx.HTTPStatusError):
        service.download_and_verify(envelope)

    assert list(temporary_root.iterdir()) == []


def test_package_modified_after_verification_is_never_installed(tmp_path, monkeypatch):
    service, envelope = signed_release()
    temporary_root = tmp_path / "temporary"
    temporary_root.mkdir()
    monkeypatch.setattr(update_module.tempfile, "tempdir", str(temporary_root))
    real_client = httpx.Client
    monkeypatch.setattr(
        update_module.httpx,
        "Client",
        lambda **kwargs: real_client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, content=PACKAGE)
            ),
            **kwargs,
        ),
    )
    package_path = service.download_and_verify(envelope)
    package_path.write_bytes(b"modified package")

    with pytest.raises(ValueError, match="changed after verification"):
        service.install(package_path)


def test_install_rejects_package_not_verified_during_this_session(tmp_path):
    service, _envelope = signed_release()
    package_path = tmp_path / "Intentra-Setup.exe"
    package_path.write_bytes(PACKAGE)

    with pytest.raises(ValueError, match="Only a package verified"):
        service.install(package_path)


def _prepare_install_test(tmp_path, monkeypatch, shell_execute):
    service, envelope = signed_release()
    release = service._verify_release(envelope)
    install_root = tmp_path / "install"
    install_root.mkdir()
    (install_root / "Intentra.exe").write_bytes(b"previous working app")
    user_data_root = tmp_path / "user-data" / "Intentra"
    user_data_root.mkdir(parents=True)
    service.recovery_manager = UpdateRecoveryManager(install_root, user_data_root)

    temporary_root = tmp_path / "temporary"
    package_directory = temporary_root / "intentra-update-test"
    package_directory.mkdir(parents=True)
    package_path = package_directory / "Intentra-Setup.exe"
    package_path.write_bytes(PACKAGE)
    monkeypatch.setattr(update_module.tempfile, "tempdir", str(temporary_root))
    service._verified_packages[package_path.resolve()] = VerifiedPackage(
        release=release,
        sha256=hashlib.sha256(PACKAGE).hexdigest(),
        size=len(PACKAGE),
    )
    monkeypatch.setitem(
        sys.modules,
        "win32api",
        SimpleNamespace(ShellExecute=shell_execute),
    )
    monkeypatch.setitem(
        sys.modules,
        "win32con",
        SimpleNamespace(SW_SHOWNORMAL=1),
    )
    monkeypatch.setitem(sys.modules, "pywintypes", SimpleNamespace(error=OSError))
    return service, package_path, install_root


def test_install_prepares_rollback_and_launches_verified_setup(tmp_path, monkeypatch):
    shell_args = []
    service, package_path, install_root = _prepare_install_test(
        tmp_path,
        monkeypatch,
        lambda *args: shell_args.append(args) or 33,
    )

    service.install(package_path)

    state = service.recovery_manager._read_state()
    assert state["phase"] == "installing"
    assert state["pending_version"] == "1.1.0"
    assert shell_args[0][1] == "runas"
    assert shell_args[0][2] == str(package_path)
    assert shell_args[0][3] == (
        "/INTENTRAUPDATE=1 /PREVIOUSVERSION=1.0.0 "
        "/PREVIOUSLOCATION=legacy"
    )
    assert (install_root / "Intentra.exe").read_bytes() == b"previous working app"


def test_failed_installer_launch_clears_pending_rollback_state(tmp_path, monkeypatch):
    service, package_path, _install_root = _prepare_install_test(
        tmp_path,
        monkeypatch,
        lambda *_args: 31,
    )

    with pytest.raises(OSError, match="could not launch"):
        service.install(package_path)

    state = service.recovery_manager._read_state()
    assert state["phase"] == "healthy"
    assert state["pending_version"] is None
