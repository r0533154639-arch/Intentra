from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from dotenv import load_dotenv
from pymongo import MongoClient


APPLICATION_ID = "27B6E3F7-42E8-4BE3-8E2E-2637A8F0C491"
RELEASE_CHANNEL = "stable"
RELEASE_CHANNELS = frozenset({"stable", "test"})
MAX_PACKAGE_SIZE = 2 * 1024 * 1024 * 1024
VERSION_PATTERN = re.compile(
    r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
)
FILENAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,123}\.exe")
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


def load_private_key(path: Path, password: bytes) -> Ed25519PrivateKey:
    key = serialization.load_pem_private_key(path.read_bytes(), password=password)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("Signing key must be an Ed25519 private key")
    return key


def canonical_manifest_bytes(manifest: dict) -> bytes:
    if set(manifest) != MANIFEST_FIELDS:
        raise ValueError("Update manifest fields do not match the supported schema")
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


def version_tuple(version: str) -> tuple[int, int, int]:
    if not isinstance(version, str) or VERSION_PATTERN.fullmatch(version) is None:
        raise ValueError("Versions must use major.minor.patch format")
    return tuple(int(part) for part in version.split("."))


def validate_package_filename(filename: str) -> None:
    if (
        not isinstance(filename, str)
        or FILENAME_PATTERN.fullmatch(filename) is None
        or ".." in filename
        or Path(filename).name != filename
    ):
        raise ValueError("Package filename must be a plain Windows .exe filename")
    reserved_names = {"CON", "PRN", "AUX", "NUL"}
    reserved_names.update(f"COM{index}" for index in range(1, 10))
    reserved_names.update(f"LPT{index}" for index in range(1, 10))
    if filename.split(".", 1)[0].upper() in reserved_names:
        raise ValueError("Package filename uses a reserved Windows device name")


def create_release_document(
    package_path: Path,
    version: str,
    platform: str,
    download_url: str,
    release_notes: str,
    minimum_supported_version: str,
    signing_key: Ed25519PrivateKey,
    channel: str = RELEASE_CHANNEL,
) -> dict:
    version_parts = version_tuple(version)
    minimum_parts = version_tuple(minimum_supported_version)
    if minimum_parts > version_parts:
        raise ValueError("Minimum supported version cannot exceed the release version")
    if platform != "windows":
        raise ValueError("Only Windows releases are supported")
    if channel not in RELEASE_CHANNELS:
        raise ValueError("Unsupported release channel")
    validate_package_filename(package_path.name)

    parsed_url = urlparse(download_url)
    if (
        parsed_url.scheme != "https"
        or not parsed_url.hostname
        or parsed_url.username
        or parsed_url.password
        or parsed_url.fragment
    ):
        raise ValueError("Release packages must be hosted at an HTTPS URL")
    try:
        parsed_url.port
    except ValueError as exc:
        raise ValueError("Release package URL port is invalid") from exc

    hasher = hashlib.sha256()
    size = 0
    with package_path.open("rb") as package:
        for chunk in iter(lambda: package.read(1024 * 1024), b""):
            hasher.update(chunk)
            size += len(chunk)
    if size <= 0 or size > MAX_PACKAGE_SIZE:
        raise ValueError("Release package size is outside the permitted range")

    published_at = datetime.now(timezone.utc)
    manifest = {
        "schema_version": 1,
        "application_id": APPLICATION_ID,
        "version": version,
        "channel": channel,
        "platform": platform,
        "package_filename": package_path.name,
        "download_url": download_url,
        "sha256": hasher.hexdigest(),
        "size": size,
        "minimum_supported_version": minimum_supported_version,
        "release_notes": release_notes,
        "published_at": published_at.isoformat(),
    }
    manifest_bytes = canonical_manifest_bytes(manifest)
    return {
        "version": version,
        "platform": platform,
        "channel": channel,
        "published_at": published_at,
        "manifest": manifest,
        "signature": base64.b64encode(signing_key.sign(manifest_bytes)).decode("ascii"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish signed Intentra release metadata to MongoDB")
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--platform", default="windows")
    parser.add_argument("--channel", choices=sorted(RELEASE_CHANNELS), required=True)
    parser.add_argument("--download-url", required=True)
    parser.add_argument("--release-notes", required=True)
    parser.add_argument("--minimum-supported-version", required=True)
    parser.add_argument("--private-key", required=True, type=Path)
    args = parser.parse_args()

    if not args.package.is_file():
        raise FileNotFoundError(f"Package file does not exist: {args.package}")
    expected_key_name = f"intentra-{args.channel}.private.pem"
    if args.private_key.name != expected_key_name:
        raise ValueError(f"The {args.channel} release must use {expected_key_name}")
    repository_root = Path(__file__).resolve().parents[2]
    if args.private_key.resolve().is_relative_to(repository_root):
        raise ValueError("Store the private signing key outside the repository")
    version_tuple(args.version)
    version_tuple(args.minimum_supported_version)

    load_dotenv()
    mongo_uri = os.getenv("MONGODB_URI")
    database_name = os.getenv("MONGODB_DB_NAME", "intentra")
    if not mongo_uri:
        raise RuntimeError("MONGODB_URI must be configured")

    password_env_var = (
        "INTENTRA_UPDATE_SIGNING_PASSWORD"
        if args.channel == "stable"
        else "INTENTRA_TEST_UPDATE_SIGNING_PASSWORD"
    )
    password = os.getenv(password_env_var)
    if not password:
        raise RuntimeError(f"{password_env_var} must be set in the release environment")
    signing_key = load_private_key(args.private_key, password.encode("utf-8"))
    release = create_release_document(
        args.package,
        args.version,
        args.platform,
        args.download_url,
        args.release_notes,
        args.minimum_supported_version,
        signing_key,
        args.channel,
    )
    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
        client[database_name]["updates"].replace_one(
            {
                "platform": args.platform,
                "channel": args.channel,
                "version": args.version,
            },
            release,
            upsert=True,
        )
    finally:
        client.close()
    print(
        f"Published signed {args.channel} {args.platform} release {args.version} "
        f"with SHA-256 {release['manifest']['sha256']}"
    )


if __name__ == "__main__":
    main()
