"""Entrypoint: python -m ultimate_bot"""

import logging

from telegram import Update

from ultimate_bot.app import build_application
from ultimate_bot.config import Settings


def main() -> None:
    settings = Settings()  # values come from env / .env
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # httpx logs every request URL, which contains the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    build_application(settings).run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
