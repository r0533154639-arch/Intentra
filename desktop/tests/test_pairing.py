from __future__ import annotations

import base64
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from PySide6.QtWidgets import QApplication

from app.configuration import INTENTRA_WEB_APP_URL
from services.settings_sync import PENDING_PAIRING_CACHE_KEY, SettingsSyncService
from storage.settings_cache import SettingsCache
from ui.pairing_panel import PairingPanel
from user.device_identity import DeviceIdentity, DeviceIdentityStore


class MemoryCache:
    def __init__(self):
        self.values = {}
        self.lock = threading.Lock()

    def get(self, key):
        with self.lock:
            return self.values.get(key)

    def set(self, key, value):
        with self.lock:
            self.values[key] = value

    def delete(self, key):
        with self.lock:
            self.values.pop(key, None)


class FakeApiClient:
    def __init__(self, expirations=None, delay=0, device_id=None):
        self.expirations = list(expirations or [])
        self.delay = delay
        self.device_id = device_id or IDENTITY.device_id
        self.pairing_requests = []
        self.status = {"status": "pending"}

    def post(self, path, payload):
        if self.delay:
            time.sleep(self.delay)
        self.pairing_requests.append((path, payload))
        code = f"PAIR{len(self.pairing_requests):08d}"
        expiration = (
            self.expirations.pop(0)
            if self.expirations
            else (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
        )
        return {
            "device_id": self.device_id,
            "pairing_code": code,
            "expires_at": expiration,
        }

    def get(self, path, extra_headers=None):
        if path.endswith("/settings"):
            request = httpx.Request("GET", f"https://api.example.test{path}")
            response = httpx.Response(404, request=request)
            raise httpx.HTTPStatusError(
                "Device is not paired",
                request=request,
                response=response,
            )
        return self.status


IDENTITY = DeviceIdentity(
    os_user_identifier="S-1-5-21-test-user",
    installation_id="installation-stable",
    device_id="device-stable",
    device_key="device-key-stable",
    device_name="test-desktop",
)


@pytest.fixture
def protected_state(monkeypatch):
    monkeypatch.setattr(
        DeviceIdentityStore,
        "_windows_user_sid",
        staticmethod(lambda: "S-1-5-21-test-user"),
    )
    monkeypatch.setattr(
        DeviceIdentityStore,
        "_protect_device_key",
        staticmethod(lambda key: f"protected:{key}"),
    )
    monkeypatch.setattr(
        DeviceIdentityStore,
        "_unprotect_device_key",
        staticmethod(lambda protected: protected.removeprefix("protected:")),
    )
    monkeypatch.setattr(
        DeviceIdentityStore,
        "protect_local_secret",
        staticmethod(lambda secret: base64.b64encode(secret.encode("utf-8")).decode("ascii")),
    )
    monkeypatch.setattr(
        DeviceIdentityStore,
        "unprotect_local_secret",
        staticmethod(
            lambda protected: base64.b64decode(protected, validate=True).decode("utf-8")
        ),
    )


def test_unexpired_pairing_code_is_reused_after_service_recreation(protected_state, tmp_path):
    cache = SettingsCache(tmp_path / "settings.db")
    api = FakeApiClient()
    try:
        first = SettingsSyncService(api, cache).synchronize(IDENTITY)
        second = SettingsSyncService(api, cache).synchronize(IDENTITY)

        assert second["pairing_code"] == first["pairing_code"]
        assert len(api.pairing_requests) == 1
        assert first["device_id"] == IDENTITY.device_id
    finally:
        cache.close()


def test_expired_pairing_code_is_replaced_without_changing_device_identity(
    protected_state, tmp_path
):
    cache = SettingsCache(tmp_path / "settings.db")
    try:
        identity_store = DeviceIdentityStore(cache)
        original_identity = identity_store.load_or_create()
        cache.set(
            PENDING_PAIRING_CACHE_KEY,
            DeviceIdentityStore.protect_local_secret(
                json.dumps(
                    {
                        "device_id": original_identity.device_id,
                        "pairing_code": "EXPIRED-CODE",
                        "expires_at": (
                            datetime.now(timezone.utc) - timedelta(seconds=1)
                        ).isoformat(),
                    }
                )
            ),
        )
        api = FakeApiClient(device_id=original_identity.device_id)
        service = SettingsSyncService(api, cache)

        replacement = service.start_pairing(original_identity)
        reloaded_identity = identity_store.load_or_create()

        assert replacement["pairing_code"] != "EXPIRED-CODE"
        assert len(api.pairing_requests) == 1
        assert reloaded_identity.device_id == original_identity.device_id
        assert reloaded_identity.device_key == original_identity.device_key
        assert all(
            payload["installation_id"] == original_identity.installation_id
            and payload["device_key"] == original_identity.device_key
            for _, payload in api.pairing_requests
        )
    finally:
        cache.close()


def test_server_expired_status_allows_a_new_pairing_code(protected_state):
    api = FakeApiClient()
    service = SettingsSyncService(api, MemoryCache())
    service.start_pairing(IDENTITY)
    api.status = {"status": "expired"}

    assert service.poll_pairing(IDENTITY) == {"status": "expired"}
    replacement = service.start_pairing(IDENTITY)

    assert replacement["pairing_code"] == "PAIR00000002"
    assert len(api.pairing_requests) == 2


def test_parallel_pairing_requests_issue_only_one_code(protected_state):
    api = FakeApiClient(delay=0.05)
    cache = MemoryCache()
    services = [SettingsSyncService(api, cache) for _ in range(6)]

    with ThreadPoolExecutor(max_workers=6) as executor:
        results = list(
            executor.map(
                lambda index: services[index].start_pairing(IDENTITY),
                range(6),
            )
        )

    assert len(api.pairing_requests) == 1
    assert {result["pairing_code"] for result in results} == {"PAIR00000001"}


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def test_pairing_panel_copies_current_code_and_opens_public_devices_link(
    qt_app, monkeypatch
):
    opened_urls = []
    monkeypatch.setattr(
        "ui.pairing_panel.QDesktopServices.openUrl",
        lambda url: opened_urls.append(url) or True,
    )
    panel = PairingPanel(INTENTRA_WEB_APP_URL)
    clipboard = QApplication.clipboard()
    previous_clipboard_text = clipboard.text()
    panel.set_pairing(
        "PAIRING-CODE-1",
        (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
    )

    try:
        panel.copy_button.click()
        assert clipboard.text() == "PAIRING-CODE-1"
        assert panel.copy_confirmation.text() == "הקוד הועתק בהצלחה"
        assert panel.title.text() == "חיבור המחשב לחשבון שלך"
        assert panel.explanation.text() == "היכנסו לאתר Intentra והזינו את קוד הצימוד"

        panel.set_pairing(
            "PAIRING-CODE-2",
            (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
        )
        panel.copy_button.click()
        assert clipboard.text() == "PAIRING-CODE-2"

        panel.website_link.click()
        assert len(opened_urls) == 1
        assert opened_urls[0].toString() == INTENTRA_WEB_APP_URL.rstrip("/") + "/devices"
        assert panel.expiration_label.text().startswith("הקוד בתוקף עוד:")
    finally:
        clipboard.setText(previous_clipboard_text)
        panel.close()
