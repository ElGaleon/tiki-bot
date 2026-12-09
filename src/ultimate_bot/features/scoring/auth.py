"""Telegram Mini App init data: the signed proof of who opened the app.

https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
"""

import hashlib
import hmac
import json
from urllib.parse import parse_qsl

from ultimate_bot.config import INIT_DATA_MAX_AGE_SECONDS


class InitDataError(ValueError):
    pass


def sign(fields: dict[str, str], bot_token: str) -> str:
    """The `hash` Telegram puts in init data for these fields."""
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    return hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()


def verify_init_data(init_data: str, bot_token: str, now: float) -> int:
    """Telegram user id of a valid, fresh init data string; raises InitDataError otherwise."""
    fields = dict(parse_qsl(init_data, keep_blank_values=True))
    received = fields.pop("hash", "")
    if not received or not hmac.compare_digest(received, sign(fields, bot_token)):
        raise InitDataError("bad signature")
    try:
        auth_date = int(fields["auth_date"])
        user_id = int(json.loads(fields["user"])["id"])
    except (KeyError, ValueError, TypeError) as err:
        raise InitDataError("missing fields") from err
    if now - auth_date > INIT_DATA_MAX_AGE_SECONDS:
        raise InitDataError("expired")
    return user_id
