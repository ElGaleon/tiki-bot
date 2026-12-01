"""Runtime settings (from env / .env) and fixed schedule constants."""

from datetime import time
from zoneinfo import ZoneInfo

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

TZ = ZoneInfo("Europe/Rome")

# Fixed the daily schedule (Europe/Rome).
# Constants on purpose: they are team rules, not deploy knobs.
POLL_OPEN_AT = time(7, 0)
POLL_PING_AT = time(13, 0)
POLL_CLOSE_AT = time(15, 0)
BIRTHDAYS_AT = time(9, 0)
MONTHLY_SUMMARY_AT = time(9, 0)
MATERIALIZE_AT = time(0, 5)

SCHEDULE_HORIZON_DAYS = 14
GYM_WEEKLY_TARGET = 2
EQUIPMENT_DUTY_COUNT = 4
EQUIPMENT_WINDOW_DAYS = 28
ADMIN_CACHE_TTL_SECONDS = 300
WEATHER_TIMEOUT_SECONDS = 5.0
CONVERSATION_TIMEOUT_SECONDS = 600


class DatabaseSettings(BaseSettings):
    """Only what migrations need, so Alembic runs without the bot token."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///data/bot.db"


class Settings(DatabaseSettings):
    bot_token: SecretStr
    group_chat_id: int
    log_level: str = "INFO"
