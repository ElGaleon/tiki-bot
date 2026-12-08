import sys
from collections.abc import AsyncIterator
from datetime import datetime, time
from pathlib import Path

import pytest

from tests.scenarios.world import Clock, World, frozen_datetime
from ultimate_bot.config import TZ
from ultimate_bot.core import timeutil

# Fixed times as the specs state them. Modules import them by value, so a local experiment in
# config.py (e.g. POLL_OPEN_AT = 07:00) would break the day order of every scenario; it is
# reported once by test_fixed_times_match_specs instead.
SPEC_TIMES = {
    "POLL_OPEN_AT": time(16, 0),
    "CARPOOL_OPEN_AT": time(7, 0),
    "POLL_PING_AT": time(13, 0),
    "POLL_CLOSE_AT": time(15, 0),
    "BIRTHDAYS_AT": time(9, 0),
    "MONTHLY_SUMMARY_AT": time(9, 0),
    "MATERIALIZE_AT": time(0, 5),
}

# Thursday 26 Nov 2026, before the 00:05 planning job.
START = datetime(2026, 11, 26, 0, 0, tzinfo=TZ)


@pytest.fixture
async def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[World]:
    for name, module in list(sys.modules.items()):
        if name.startswith(("ultimate_bot", "tests.scenarios")):
            for attr, value in SPEC_TIMES.items():
                if hasattr(module, attr):
                    monkeypatch.setattr(module, attr, value)
    clock = Clock(START)
    monkeypatch.setattr(timeutil, "datetime", frozen_datetime(clock))
    w = World(tmp_path, clock)
    await w.start()
    yield w
    await w.stop()
    assert not w.tg.unknown, (
        f"bot called Bot API methods FakeTelegram does not know: {w.tg.unknown}"
    )
