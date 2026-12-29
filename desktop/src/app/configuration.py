from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from app.paths import intentra_user_directory, resource_path


def _load_bundled_environment() -> None:
    if not os.getenv("INTENTRA_UPDATE_PUBLIC_KEY", "").strip():
        os.environ.pop("INTENTRA_UPDATE_PUBLIC_KEY", None)
    load_dotenv(resource_path("intentra.env"), override=False)


_load_bundled_environment()
load_dotenv(Path(__file__).resolve().parents[3] / ".env", override=False)

INTENTRA_WEB_APP_URL = "https://intentra-web-413439870379.me-west1.run.app/"


@dataclass
class DesktopConfig:
    app_name: str = "Intentra"
    server_base_url: str = "http://localhost:8000"
    cache_path: Path = field(
        default_factory=lambda: intentra_user_directory() / "settings_cache.db"
    )
    camera_index: int = 0
    update_public_key: str = ""
    update_channel: str = "stable"
    debug: bool = False
    web_app_url: str = INTENTRA_WEB_APP_URL

    @classmethod
    def load(cls) -> "DesktopConfig":
        return cls(
            server_base_url=os.getenv("INTENTRA_API_BASE_URL", "http://localhost:8000").rstrip("/"),
            web_app_url=INTENTRA_WEB_APP_URL,
            cache_path=Path(
                os.getenv(
                    "INTENTRA_CACHE_PATH",
                    str(intentra_user_directory() / "settings_cache.db"),
                )
            ),
            camera_index=int(os.getenv("INTENTRA_CAMERA_INDEX", "0")),
            update_public_key=os.getenv("INTENTRA_UPDATE_PUBLIC_KEY", ""),
            update_channel=os.getenv("INTENTRA_RELEASE_CHANNEL", "stable").strip().lower(),
            debug=os.getenv("INTENTRA_DEBUG", "false").lower() == "true",
        )
