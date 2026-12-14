"""Runtime settings (from env / .env) and fixed schedule constants."""

from datetime import time, timedelta
from zoneinfo import ZoneInfo

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

TZ = ZoneInfo("Europe/Rome")

# Fixed the daily schedule (Europe/Rome).
# Constants on purpose: they are team rules, not deploy knobs.
POLL_OPEN_AT = time(16, 0)  # the day before the training
POLL_PING_AT = time(13, 0)
POLL_CLOSE_AT = time(15, 0)
BIRTHDAYS_AT = time(9, 0)
MONTHLY_SUMMARY_AT = time(9, 0)
MATERIALIZE_AT = time(0, 5)
CARPOOL_OPEN_AT = time(7, 0)  # the training day

SCHEDULE_HORIZON_DAYS = 14
GYM_WEEKLY_TARGET = 2
EQUIPMENT_DUTY_COUNT = 4
EQUIPMENT_WINDOW_DAYS = 28
MISSED_VOTES_LIMIT = 3  # unanswered polls before a pastry penalty
ADMIN_CACHE_TTL_SECONDS = 300
WEATHER_TIMEOUT_SECONDS = 5.0
CONVERSATION_TIMEOUT_SECONDS = 600

# Game stat codes and their weight in +/-, from the team's stats legend.
EVENT_WEIGHTS: dict[str, int] = {
    "M": 1,  # meta
    "A": 1,  # assist
    "D": 2,  # difesa
    "S": 1,  # giocata stella
    "F": 0,  # pull fuori
    "ES": -1,  # errore salvato
    "R": -1,  # drop
    "E": -2,  # errore
    "EG": -4,  # errore grave
}
MATCH_IMPORT_MAX_BYTES = 10 * 1024 * 1024


class DatabaseSettings(BaseSettings):
    """Only what migrations need, so Alembic runs without the bot token."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///data/bot.db"


STATS_TOKEN_MIN_LENGTH = 32
STATS_PORT = 8080  # inside the container; docker-compose maps it to 127.0.0.1 only
# Everyone may score while a field training runs: from 30 min before (to open the app while
# online) to 1 h after its end (so a queue filled offline can still be sent).
SCORER_OPEN_BEFORE = timedelta(minutes=30)
SCORER_OPEN_AFTER = timedelta(hours=1)
DEFAULT_TRAINING_LENGTH = timedelta(hours=2)  # when a training has no end time
SCORER_PORT = 8091  # match scorer Mini App + API, served by the bot process
INIT_DATA_MAX_AGE_SECONDS = 24 * 3600  # a long video review fits in one opening


class Settings(DatabaseSettings):
    bot_token: SecretStr
    group_chat_id: int
    log_level: str = "INFO"
    # Telegram user id of the bot creator, the only one allowed to /annuncio; unset = nobody.
    owner_user_id: int | None = None
    # Stats site link for /sito; both unset = site not configured.
    stats_base_url: str | None = None
    stats_token: SecretStr | None = None
    # Public HTTPS base of the match scorer Mini App; unset = /partita disabled, no server.
    webapp_base_url: str | None = None


class WebSettings(DatabaseSettings):
    """The stats site process: no bot token needed."""

    stats_token: SecretStr
    log_level: str = "INFO"
