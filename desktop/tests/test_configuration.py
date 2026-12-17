import os

import pytest

import app.configuration as configuration


@pytest.mark.parametrize(
    ("environment_value", "expected_value"),
    [
        ("", "file-key"),
        ("   ", "file-key"),
        ("environment-key", "environment-key"),
        (None, "file-key"),
    ],
)
def test_bundled_update_key_loading(
    tmp_path, monkeypatch, environment_value, expected_value
):
    key_name = "INTENTRA_UPDATE_PUBLIC_KEY"
    config_path = tmp_path / "intentra.env"
    config_path.write_text(f"{key_name}=file-key\n", encoding="utf-8")
    monkeypatch.setattr(configuration, "resource_path", lambda _: config_path)
    if environment_value is None:
        monkeypatch.delenv(key_name, raising=False)
    else:
        monkeypatch.setenv(key_name, environment_value)

    configuration._load_bundled_environment()

    assert os.environ[key_name] == expected_value
    assert configuration.DesktopConfig.load().update_public_key == expected_value
