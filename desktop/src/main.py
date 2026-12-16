import logging
import sys
from pathlib import Path

from app.application import IntentraApp
from app.paths import intentra_user_directory


def configure_logging() -> Path:
    log_directory = intentra_user_directory() / "logs"
    log_directory.mkdir(parents=True, exist_ok=True)
    log_path = log_directory / "Intentra.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stderr),
            logging.FileHandler(log_path, encoding="utf-8"),
        ],
    )
    return log_path


if __name__ == "__main__":
    configure_logging()
    try:
        app = IntentraApp()
        app.run()
    except Exception:
        logging.exception("Intentra stopped because of an unexpected error")
        raise
