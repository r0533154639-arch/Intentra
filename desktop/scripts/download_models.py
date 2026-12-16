import hashlib
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx


ROOT = Path(__file__).resolve().parents[1]
MODEL_DIRECTORY = ROOT / "models"
MODEL_HOST = "storage.googleapis.com"
MAX_MODEL_SIZE = 50 * 1024 * 1024
DOWNLOAD_TIMEOUT = httpx.Timeout(connect=10, read=30, write=10, pool=10)


@dataclass(frozen=True)
class ModelArtifact:
    url: str
    sha256: str
    size: int


MODELS: dict[str, ModelArtifact] = {
    "face_landmarker.task": ModelArtifact(
        url=(
            "https://storage.googleapis.com/download/storage/v1/"
            "b/mediapipe-models/o/face_landmarker%2Fface_landmarker%2F"
            "float16%2Flatest%2Fface_landmarker.task"
            "?generation=1683136941468629&alt=media"
        ),
        sha256="64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
        size=3_758_596,
    ),
    "hand_landmarker.task": ModelArtifact(
        url=(
            "https://storage.googleapis.com/download/storage/v1/"
            "b/mediapipe-models/o/hand_landmarker%2Fhand_landmarker%2F"
            "float16%2Flatest%2Fhand_landmarker.task"
            "?generation=1682480005356399&alt=media"
        ),
        sha256="fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1",
        size=7_819_105,
    ),
}


def download_model(client: httpx.Client, name: str, artifact: ModelArtifact) -> None:
    parsed_url = urlparse(artifact.url)
    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != MODEL_HOST
        or parsed_url.username
        or parsed_url.password
    ):
        raise ValueError(f"Unexpected model host for {name}")
    if re.fullmatch(r"[a-f0-9]{64}", artifact.sha256) is None:
        raise ValueError(f"Invalid trusted SHA-256 digest for {name}")
    if artifact.size <= 0 or artifact.size > MAX_MODEL_SIZE:
        raise ValueError(f"Invalid trusted model size for {name}")

    destination = MODEL_DIRECTORY / name
    temporary: Path | None = None
    total = 0
    digest = hashlib.sha256()
    MODEL_DIRECTORY.mkdir(parents=True, exist_ok=True)
    try:
        with client.stream(
            "GET",
            artifact.url,
            follow_redirects=False,
            timeout=DOWNLOAD_TIMEOUT,
        ) as response:
            response.raise_for_status()
            content_length = response.headers.get("content-length")
            if content_length is not None:
                try:
                    reported_size = int(content_length)
                except ValueError as exc:
                    raise ValueError(f"Invalid Content-Length for {name}") from exc
                if reported_size != artifact.size:
                    raise ValueError(f"Unexpected model size for {name}")

            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=f".{name}.",
                suffix=".download",
                dir=MODEL_DIRECTORY,
                delete=False,
            ) as output:
                temporary = Path(output.name)
                for chunk in response.iter_bytes():
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > artifact.size or total > MAX_MODEL_SIZE:
                        raise ValueError(f"Unexpected model size for {name}")
                    digest.update(chunk)
                    output.write(chunk)

        if total != artifact.size:
            raise ValueError(f"Incomplete model download for {name}")
        if digest.hexdigest() != artifact.sha256:
            raise ValueError(f"Downloaded model SHA-256 does not match for {name}")

        os.replace(temporary, destination)
        temporary = None
        print(f"Downloaded {name} ({total} bytes)")
    finally:
        if temporary is not None:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass


def main() -> None:
    with httpx.Client(follow_redirects=False, timeout=DOWNLOAD_TIMEOUT) as client:
        for name, artifact in MODELS.items():
            download_model(client, name, artifact)


if __name__ == "__main__":
    main()
