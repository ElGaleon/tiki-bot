from typing import Any

from pydantic import SecretStr
from telegram import Update, User

from ultimate_bot.app import build_application
from ultimate_bot.config import Settings


def test_application_wires_features_and_jobs() -> None:
    settings = Settings(
        bot_token=SecretStr("123456:TEST"),
        group_chat_id=-100,
        database_url="sqlite+aiosqlite:///:memory:",
        _env_file=None,
    )
    app = build_application(settings)
    commands = {
        c
        for handlers in app.handlers.values()
        for h in handlers
        for c in getattr(h, "commands", set())
    }
    assert {
        "imposta_topic", "registrami", "classifica", "stats", "paste", "presenze",
        "allenamento", "stagione",
    } <= commands  # fmt: skip
    assert app.job_queue is not None
    names = {j.name for j in app.job_queue.jobs()}
    assert {
        "materialize", "poll_open", "poll_ping", "poll_close",
        "monthly_summary", "birthdays", "poll_catch_up",
    } <= names  # fmt: skip


def _first_handler_name(app: Any, text: str) -> str | None:
    """Name of the conversation in group 0 that would take a private /start message."""
    update = Update.de_json(
        {
            "update_id": 1,
            "message": {
                "message_id": 1,
                "date": 0,
                "chat": {"id": 5, "type": "private"},
                "from": {"id": 5, "is_bot": False, "first_name": "Mario"},
                "text": text,
                "entities": [{"type": "bot_command", "offset": 0, "length": 6}],
            },
        },
        app.bot,
    )
    for handler in app.handlers[0]:
        if handler.check_update(update):
            return getattr(handler, "name", type(handler).__name__)
    return None


def test_start_payload_routing() -> None:
    settings = Settings(
        bot_token=SecretStr("123456:TEST"),
        group_chat_id=-100,
        database_url="sqlite+aiosqlite:///:memory:",
        _env_file=None,
    )
    app = build_application(settings)
    # CommandHandler reads bot.username, normally filled by get_me() at initialize.
    app.bot._bot_user = User(1, "bot", is_bot=True, username="team_bot")
    assert _first_handler_name(app, "/start cp_12") == "carpool_offer"
    assert _first_handler_name(app, "/start") == "registration"
    assert _first_handler_name(app, "/start registrami") == "registration"
    assert app.job_queue is not None
    assert {"carpool_open", "carpool_catch_up"} <= {j.name for j in app.job_queue.jobs()}
