from datetime import date, time
from typing import Any

import pytest
from pydantic import ValidationError

from ultimate_bot.config import Settings
from ultimate_bot.core import timeutil
from ultimate_bot.core.auth import AdminCache
from ultimate_bot.core.chat_guard import is_allowed_chat
from ultimate_bot.core.mention import mention
from ultimate_bot.core.timeutil import counted_weeks, is_birthday, previous_month


def test_settings_fail_fast_without_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.setenv("GROUP_CHAT_ID", "-100")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_mention_escapes_html() -> None:
    assert mention(42, "<b>Bob</b>") == '<a href="tg://user?id=42">&lt;b&gt;Bob&lt;/b&gt;</a>'


def test_chat_guard() -> None:
    assert is_allowed_chat("private", 1, -100)
    assert is_allowed_chat("supergroup", -100, -100)
    assert not is_allowed_chat("supergroup", -200, -100)


def test_birthday_feb_29() -> None:
    born = date(2000, 2, 29)
    assert is_birthday(born, date(2027, 2, 28))
    assert not is_birthday(born, date(2028, 2, 28))
    assert is_birthday(born, date(2028, 2, 29))
    assert is_birthday(date(1998, 3, 15), date(2026, 3, 15))


def test_previous_month_january() -> None:
    assert previous_month(date(2026, 1, 1)) == (date(2025, 12, 1), date(2025, 12, 31))


def test_counted_weeks_thursday_rule() -> None:
    # November 2026: Thursdays 5, 12, 19, 26 -> weeks starting 2, 9, 16, 23 Nov.
    weeks = counted_weeks(
        date(2026, 11, 1), date(2026, 11, 30), date(2026, 12, 7), date(2026, 1, 1)
    )
    assert weeks == [date(2026, 11, 2), date(2026, 11, 9), date(2026, 11, 16), date(2026, 11, 23)]


def test_counted_weeks_only_finished_and_after_join() -> None:
    weeks = counted_weeks(
        date(2026, 11, 1), date(2026, 11, 30), date(2026, 11, 23), date(2026, 11, 10)
    )
    # Week of 16 Nov ended Sunday 22 (< today 23); week of 2 Nov is before the join week.
    assert weeks == [date(2026, 11, 9), date(2026, 11, 16)]


class _Admin:
    def __init__(self, uid: int) -> None:
        self.user = type("U", (), {"id": uid})()


class _FakeBot:
    def __init__(self) -> None:
        self.calls = 0
        self.admins = [1]

    async def get_chat_administrators(self, _chat_id: int) -> list[Any]:
        self.calls += 1
        return [_Admin(i) for i in self.admins]


async def test_admin_cache_hit_and_expiry() -> None:
    clock = [0.0]
    cache = AdminCache(-100, ttl=300, clock=lambda: clock[0])
    bot: Any = _FakeBot()
    assert await cache.is_admin(bot, 1)
    assert not await cache.is_admin(bot, 2)
    assert bot.calls == 1
    bot.admins = [2]
    clock[0] = 299
    assert await cache.is_admin(bot, 1)  # still cached
    clock[0] = 300
    assert not await cache.is_admin(bot, 1)
    assert await cache.is_admin(bot, 2)
    assert bot.calls == 2


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("20:00-22:00", (time(20, 0), time(22, 0))),
        ("8:30-10:00", (time(8, 30), time(10, 0))),
        ("20:00", None),
        ("22:00-20:00", None),
        ("20:00-20:00", None),
        ("20:00-25:00", None),
    ],
)
def test_parse_time_range(text: str, expected: tuple[time, time] | None) -> None:
    assert timeutil.parse_time_range(text) == expected


def test_fmt_time_range() -> None:
    assert timeutil.fmt_time_range(time(20, 0), time(22, 0)) == "20:00–22:00"
    assert timeutil.fmt_time_range(time(20, 0), None) == "20:00"
