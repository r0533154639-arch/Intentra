import hashlib
from pathlib import Path

import httpx
import pytest

from scripts import download_models


MODEL_URL = (
    "https://storage.googleapis.com/download/storage/v1/"
    "b/mediapipe-models/o/test%2Fmodel.task?generation=123&alt=media"
)


def make_artifact(content, *, sha256=None, size=None):
    return download_models.ModelArtifact(
        url=MODEL_URL,
        sha256=sha256 or hashlib.sha256(content).hexdigest(),
        size=size if size is not None else len(content),
    )


def make_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_configured_hashes_match_existing_verified_models():
    for name, artifact in download_models.MODELS.items():
        path = download_models.MODEL_DIRECTORY / name
        assert path.stat().st_size == artifact.size
        assert hashlib.sha256(path.read_bytes()).hexdigest() == artifact.sha256


def test_download_with_correct_hash_atomically_replaces_existing_model(
    tmp_path, monkeypatch
):
    content = b"verified test model"
    artifact = make_artifact(content)
    destination = tmp_path / "model.task"
    destination.write_bytes(b"working model")
    monkeypatch.setattr(download_models, "MODEL_DIRECTORY", tmp_path)
    real_replace = download_models.os.replace
    replacements = []

    def checked_replace(source, target):
        source = Path(source)
        target = Path(target)
        assert source.parent == target.parent == tmp_path
        assert destination.read_bytes() == b"working model"
        assert hashlib.sha256(source.read_bytes()).hexdigest() == artifact.sha256
        replacements.append((source, target))
        real_replace(source, target)

    monkeypatch.setattr(download_models.os, "replace", checked_replace)
    with make_client(
        lambda request: httpx.Response(200, content=content)
    ) as client:
        download_models.download_model(client, destination.name, artifact)

    assert destination.read_bytes() == content
    assert len(replacements) == 1
    assert list(tmp_path.iterdir()) == [destination]


def test_incorrect_hash_preserves_existing_model_and_cleans_temporary_file(
    tmp_path, monkeypatch
):
    content = b"untrusted content"
    artifact = make_artifact(content, sha256=hashlib.sha256(b"trusted").hexdigest())
    destination = tmp_path / "model.task"
    destination.write_bytes(b"working model")
    monkeypatch.setattr(download_models, "MODEL_DIRECTORY", tmp_path)

    with make_client(
        lambda request: httpx.Response(200, content=content)
    ) as client:
        with pytest.raises(ValueError, match="SHA-256"):
            download_models.download_model(client, destination.name, artifact)

    assert destination.read_bytes() == b"working model"
    assert list(tmp_path.iterdir()) == [destination]


def test_interrupted_download_preserves_existing_model_and_cleans_temporary_file(
    tmp_path, monkeypatch
):
    content = b"complete model content"
    artifact = make_artifact(content)
    destination = tmp_path / "model.task"
    destination.write_bytes(b"working model")
    monkeypatch.setattr(download_models, "MODEL_DIRECTORY", tmp_path)

    class InterruptedStream(httpx.SyncByteStream):
        def __iter__(self):
            yield content[:5]
            raise httpx.ReadError("simulated interrupted download")

        def close(self):
            pass

    def handler(request):
        return httpx.Response(
            200,
            headers={"content-length": str(len(content))},
            stream=InterruptedStream(),
        )

    with make_client(handler) as client:
        with pytest.raises(httpx.ReadError, match="interrupted"):
            download_models.download_model(client, destination.name, artifact)

    assert destination.read_bytes() == b"working model"
    assert list(tmp_path.iterdir()) == [destination]


def test_unexpected_redirect_is_not_followed_and_preserves_existing_model(
    tmp_path, monkeypatch
):
    content = b"verified test model"
    artifact = make_artifact(content)
    destination = tmp_path / "model.task"
    destination.write_bytes(b"working model")
    monkeypatch.setattr(download_models, "MODEL_DIRECTORY", tmp_path)
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            302,
            headers={"location": "https://untrusted.example/model.task"},
        )

    with make_client(handler) as client:
        with pytest.raises(httpx.HTTPStatusError):
            download_models.download_model(client, destination.name, artifact)

    assert len(requests) == 1
    assert requests[0].url.host == download_models.MODEL_HOST
    assert destination.read_bytes() == b"working model"
    assert list(tmp_path.iterdir()) == [destination]


def test_unexpected_size_preserves_existing_model_and_cleans_temporary_file(
    tmp_path, monkeypatch
):
    content = b"model content"
    artifact = make_artifact(content, size=len(content) + 1)
    destination = tmp_path / "model.task"
    destination.write_bytes(b"working model")
    monkeypatch.setattr(download_models, "MODEL_DIRECTORY", tmp_path)

    with make_client(
        lambda request: httpx.Response(200, content=content)
    ) as client:
        with pytest.raises(ValueError, match="size"):
            download_models.download_model(client, destination.name, artifact)

    assert destination.read_bytes() == b"working model"
    assert list(tmp_path.iterdir()) == [destination]


def test_configured_urls_pin_google_storage_generations():
    expected_generations = {
        "face_landmarker.task": "1683136941468629",
        "hand_landmarker.task": "1682480005356399",
    }

    for name, artifact in download_models.MODELS.items():
        parsed_url = httpx.URL(artifact.url)
        assert parsed_url.host == download_models.MODEL_HOST
        assert parsed_url.params["generation"] == expected_generations[name]
        assert parsed_url.params["alt"] == "media"
