from __future__ import annotations

import re
from typing import Any

from app.database.mongo import get_collection


APPLICATION_ID = "27B6E3F7-42E8-4BE3-8E2E-2637A8F0C491"
RELEASE_CHANNEL = "stable"
RELEASE_CHANNELS = frozenset({"stable", "test"})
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


class UpdateService:
    def __init__(self):
        self.releases = get_collection("updates")

    @staticmethod
    def _version_tuple(version: str) -> tuple[int, ...]:
        if not isinstance(version, str) or VERSION_PATTERN.fullmatch(version) is None:
            raise ValueError("Versions must use major.minor.patch format")
        return tuple(int(part) for part in version.split("."))

    def latest(
        self,
        platform: str = "windows",
        channel: str = RELEASE_CHANNEL,
    ) -> dict[str, Any]:
        if channel not in RELEASE_CHANNELS:
            raise ValueError("Update release channel must be 'stable' or 'test'")
        release = self.releases.find_one(
            {
                "platform": platform,
                "channel": channel,
                "manifest.schema_version": 1,
                "manifest.application_id": APPLICATION_ID,
            },
            sort=[("published_at", -1)],
        )
        if release is None:
            raise LookupError(
                f"No signed {channel} update exists for platform '{platform}'"
            )
        manifest = release.get("manifest")
        signature = release.get("signature")
        if (
            not isinstance(manifest, dict)
            or set(manifest) != MANIFEST_FIELDS
            or not isinstance(signature, str)
            or release.get("version") != manifest.get("version")
            or release.get("platform") != manifest.get("platform")
            or release.get("channel") != manifest.get("channel")
        ):
            raise RuntimeError("Stored signed update manifest is incomplete or inconsistent")
        return {"manifest": manifest, "signature": signature}

    def check(
        self,
        current_version: str | None = None,
        platform: str = "windows",
        channel: str = RELEASE_CHANNEL,
    ) -> dict[str, Any]:
        current = self._version_tuple(current_version) if current_version else ()
        try:
            latest = self.latest(platform, channel)
        except LookupError:
            return {"update_available": False, "latest": None}
        latest_version = self._version_tuple(latest["manifest"]["version"])
        version_width = max(len(latest_version), len(current))
        latest_version = latest_version + (0,) * (version_width - len(latest_version))
        current = current + (0,) * (version_width - len(current))
        return {"update_available": not current_version or latest_version > current, "latest": latest}


def get_update_service() -> UpdateService:
    return UpdateService()
