"""Launcher: python -m ultimate_bot.dashboard

Serves the whole Streamlit app under /s/<STATS_TOKEN>/: any other path is a 404.
"""

import os
import sys
from pathlib import Path

from ultimate_bot.config import STATS_PORT, STATS_TOKEN_MIN_LENGTH, WebSettings

APP = Path(__file__).with_name("app.py")


def streamlit_env(token: str) -> dict[str, str]:
    """Streamlit config as env vars: the token never shows up on the command line."""
    return {
        "STREAMLIT_SERVER_BASE_URL_PATH": f"s/{token}",
        "STREAMLIT_SERVER_HEADLESS": "true",
        "STREAMLIT_SERVER_FILE_WATCHER_TYPE": "none",
        "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        "STREAMLIT_CLIENT_SHOW_ERROR_DETAILS": "none",
        "STREAMLIT_CLIENT_TOOLBAR_MODE": "viewer",
        "STREAMLIT_GLOBAL_DEVELOPMENT_MODE": "false",
    }


def main() -> None:
    settings = WebSettings()  # values come from env / .env
    token = settings.stats_token.get_secret_value()
    if len(token) < STATS_TOKEN_MIN_LENGTH:
        raise SystemExit(f"STATS_TOKEN must be at least {STATS_TOKEN_MIN_LENGTH} characters")
    os.environ.update(streamlit_env(token))
    # Inside the container; docker-compose publishes the port on 127.0.0.1 only.
    os.environ.setdefault("STREAMLIT_SERVER_ADDRESS", "0.0.0.0")
    os.environ.setdefault("STREAMLIT_SERVER_PORT", str(STATS_PORT))
    from streamlit.web import cli

    sys.argv = ["streamlit", "run", str(APP)]
    sys.exit(cli.main())


if __name__ == "__main__":
    main()
