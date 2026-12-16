from __future__ import annotations

import json
import threading
from datetime import datetime, timezone

import httpx

from services.api_client import ApiClient
from storage.settings_cache import SettingsCache
from user.device_identity import DeviceIdentity, DeviceIdentityStore

PENDING_PAIRING_CACHE_KEY = "pending_pairing"
_PAIRING_LOCK = threading.Lock()


class SettingsSyncService:
    def __init__(self, api_client: ApiClient, cache: SettingsCache):
        self.api_client = api_client
        self.cache = cache
        self._pairing_lock = _PAIRING_LOCK

    @staticmethod
    def _parse_expiration(expires_at: str) -> datetime:
        if not isinstance(expires_at, str):
            raise ValueError("Pairing expiration must be an ISO timestamp")
        parsed = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    def _cached_pairing(self, identity: DeviceIdentity) -> dict | None:
        protected = self.cache.get(PENDING_PAIRING_CACHE_KEY)
        if protected is None:
            return None

        try:
            payload = json.loads(DeviceIdentityStore.unprotect_local_secret(protected))
            if not isinstance(payload, dict) or not {
                "device_id",
                "pairing_code",
                "expires_at",
            }.issubset(payload):
                raise ValueError("Saved pairing state is incomplete")
        except (ValueError, TypeError, OSError) as exc:
            raise RuntimeError(
                "Could not read the saved pairing code; refusing to replace it"
            ) from exc

        if payload["device_id"] != identity.device_id:
            self.cache.delete(PENDING_PAIRING_CACHE_KEY)
            return None
        if not isinstance(payload["pairing_code"], str) or not payload["pairing_code"]:
            raise RuntimeError("The saved pairing code is invalid")

        try:
            expires_at = self._parse_expiration(payload["expires_at"])
        except (TypeError, ValueError) as exc:
            raise RuntimeError(
                "Could not verify the saved pairing code expiration"
            ) from exc
        if expires_at <= datetime.now(timezone.utc):
            self.cache.delete(PENDING_PAIRING_CACHE_KEY)
            return None

        return {
            "status": "pairing_required",
            "device_id": payload["device_id"],
            "pairing_code": payload["pairing_code"],
            "expires_at": payload["expires_at"],
        }

    def _clear_cached_pairing(self) -> None:
        with self._pairing_lock:
            self.cache.delete(PENDING_PAIRING_CACHE_KEY)

    def load_cached_settings(self) -> dict | None:
        payload = self.cache.get("user_settings")
        return json.loads(payload) if payload else None

    def save_cached_settings(self, payload: dict) -> None:
        self.cache.set("user_settings", json.dumps(payload))

    def synchronize(self, identity: DeviceIdentity) -> dict:
        try:
            response = self.api_client.get(
                f"/api/devices/{identity.device_id}/settings",
                extra_headers={"X-Device-Key": identity.device_key},
            )
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 404:
                raise
            return self.start_pairing(identity)
        except (httpx.NetworkError, httpx.TimeoutException) as exc:
            cached = self.load_cached_settings()
            if cached is None:
                raise ConnectionError("Server is unavailable and no cached settings exist") from exc
            return {"status": "offline_cached", "settings": cached}

        pending_calibration = self.cache.get("pending_calibration")
        if pending_calibration:
            response = self.api_client.put(
                f"/api/devices/{identity.device_id}/settings/calibration",
                {"calibration_data": json.loads(pending_calibration)},
                extra_headers={"X-Device-Key": identity.device_key},
            )
            self.cache.delete("pending_calibration")
        self._clear_cached_pairing()
        self.save_cached_settings(response)
        return {"status": "ready", "settings": response}

    def start_pairing(self, identity: DeviceIdentity) -> dict:
        with self._pairing_lock:
            active_pairing = self._cached_pairing(identity)
            if active_pairing is not None:
                return active_pairing

            try:
                pairing = self.api_client.post(
                    "/api/devices/pairing-codes",
                    {
                        "os_user_identifier": identity.os_user_identifier,
                        "installation_id": identity.installation_id,
                        "device_name": identity.device_name,
                        "desktop_version": "1.0.0",
                        "device_key": identity.device_key,
                    },
                )
            except (httpx.NetworkError, httpx.TimeoutException) as exc:
                cached = self.load_cached_settings()
                if cached is not None:
                    return {"status": "offline_cached", "settings": cached}
                raise ConnectionError("Could not contact the server to pair this desktop") from exc

            if pairing.get("device_id") != identity.device_id:
                raise RuntimeError("The server returned a pairing code for another device")
            pairing_code = pairing.get("pairing_code")
            expires_at = pairing.get("expires_at")
            if not isinstance(pairing_code, str) or not pairing_code:
                raise RuntimeError("The server returned an invalid pairing code")
            try:
                if self._parse_expiration(expires_at) <= datetime.now(timezone.utc):
                    raise RuntimeError("The server returned an expired pairing code")
            except (TypeError, ValueError) as exc:
                raise RuntimeError("The server returned an invalid pairing expiration") from exc

            state = {
                "device_id": identity.device_id,
                "pairing_code": pairing_code,
                "expires_at": expires_at,
            }
            self.cache.set(
                PENDING_PAIRING_CACHE_KEY,
                DeviceIdentityStore.protect_local_secret(json.dumps(state)),
            )
            return {
                "status": "pairing_required",
                "device_id": identity.device_id,
                "pairing_code": pairing_code,
                "expires_at": expires_at,
            }

    def poll_pairing(self, identity: DeviceIdentity) -> dict:
        with self._pairing_lock:
            try:
                status = self.api_client.get(
                    f"/api/devices/pairing-codes/{identity.device_id}",
                    extra_headers={"X-Device-Key": identity.device_key},
                )
            except (httpx.NetworkError, httpx.TimeoutException) as exc:
                cached = self.load_cached_settings()
                if cached is not None:
                    return {"status": "offline_cached", "settings": cached}
                raise ConnectionError(
                    "Could not contact the server to check device pairing"
                ) from exc

            if status["status"] == "expired":
                self.cache.delete(PENDING_PAIRING_CACHE_KEY)
                return {"status": "expired"}
            if status["status"] != "paired":
                return {"status": status["status"]}
            self.cache.delete(PENDING_PAIRING_CACHE_KEY)

        try:
            return self.synchronize(identity)
        except (httpx.NetworkError, httpx.TimeoutException) as exc:
            cached = self.load_cached_settings()
            if cached is not None:
                return {"status": "offline_cached", "settings": cached}
            raise ConnectionError("Could not contact the server to check device pairing") from exc

    def save_calibration(self, identity: DeviceIdentity, calibration_data: dict) -> dict:
        self.cache.set("pending_calibration", json.dumps(calibration_data))
        settings = self.load_cached_settings() or {
            "gaze": {"smoothing": 0.5, "sensitivity": 1.0, "calibration_data": {}},
            "gestures": {},
            "scroll": {},
        }
        settings["gaze"]["calibration_data"] = calibration_data
        self.save_cached_settings(settings)
        try:
            settings = self.api_client.put(
                f"/api/devices/{identity.device_id}/settings/calibration",
                {"calibration_data": calibration_data},
                extra_headers={"X-Device-Key": identity.device_key},
            )
        except (httpx.NetworkError, httpx.TimeoutException):
            return settings
        self.cache.delete("pending_calibration")
        self.save_cached_settings(settings)
        return settings
