import json
from urllib.parse import urlencode

import pytest

from tests.scenarios.coverage import covers
from ultimate_bot.features.scoring.auth import InitDataError, sign, verify_init_data

TOKEN = "123456:TEST"
NOW = 1_800_000_000


def init_data(user_id: int = 42, auth_date: int = NOW, token: str = TOKEN, **extra: str) -> str:
    fields = {"auth_date": str(auth_date), "user": json.dumps({"id": user_id}), **extra}
    return urlencode({**fields, "hash": sign(fields, token)})


def test_valid_init_data() -> None:
    assert verify_init_data(init_data(query_id="q"), TOKEN, NOW + 60) == 42


@covers("match-scoring", "Accesso ai dati solo da admin autenticati", "Firma alterata")
def test_tampered_init_data() -> None:
    forged = init_data(7).replace("%22id%22%3A+7", "%22id%22%3A+1")
    assert forged != init_data(7)
    for bad in (forged, init_data(token="999:OTHER"), "auth_date=1&user=%7B%7D"):
        with pytest.raises(InitDataError):
            verify_init_data(bad, TOKEN, NOW)


def test_expired_init_data() -> None:
    with pytest.raises(InitDataError, match="expired"):
        verify_init_data(init_data(auth_date=NOW - 24 * 3600 - 1), TOKEN, NOW)
