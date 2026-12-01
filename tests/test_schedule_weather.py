from datetime import date, datetime, time

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.config import TZ
from ultimate_bot.db.models import SESSION_CANCELLED, TrainingSession
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.weather.service import fetch_forecast

TODAY = date(2026, 11, 26)  # Thursday
PARK = schedule.Place("Parco Nord", 45.5, 9.2)


async def _count(db: AsyncSession) -> int:
    return (await db.execute(select(func.count()).select_from(TrainingSession))).scalar_one()


def test_parse_slot() -> None:
    assert schedule.parse_slot("mar 20:00-22:00 Parco Nord") == (
        1, time(20, 0), time(22, 0), "Parco Nord",
    )  # fmt: skip
    with pytest.raises(schedule.ScheduleError):
        schedule.parse_slot("xyz 20:00-22:00 Parco")
    with pytest.raises(schedule.ScheduleError):
        schedule.parse_coords("abc")


async def test_materialize_is_idempotent(db: AsyncSession) -> None:
    await schedule.add_recurring(db, 1, time(20, 0), PARK, TODAY)  # Tuesdays
    assert await _count(db) == 2  # 1 Dec and 8 Dec within 14 days
    assert await schedule.materialize(db, TODAY) == 0
    assert await _count(db) == 2


async def test_recurring_edit_skips_modified_sessions(db: AsyncSession) -> None:
    rec = await schedule.add_recurring(db, 1, time(20, 0), PARK, TODAY)
    first, second = await schedule.upcoming(db, TODAY)
    await schedule.edit_session(db, first.id, time(21, 0), None)
    await schedule.update_recurring(db, rec.id, 1, time(19, 0), PARK, TODAY)
    assert first.start_time == time(21, 0)
    assert second.start_time == time(19, 0)


async def test_recurring_weekday_change_and_deactivate(db: AsyncSession) -> None:
    rec = await schedule.add_recurring(db, 1, time(20, 0), PARK, TODAY)
    await schedule.update_recurring(db, rec.id, 3, time(20, 0), PARK, TODAY)  # Thursday
    days = [s.date.weekday() for s in await schedule.upcoming(db, TODAY)]
    assert days and set(days) == {3}
    await schedule.deactivate_recurring(db, rec.id, TODAY)
    assert await schedule.upcoming(db, TODAY) == []
    assert await schedule.materialize(db, TODAY) == 0


async def test_cancelled_session_not_listed(db: AsyncSession) -> None:
    extra = await schedule.add_extra(db, TODAY, time(18, 0), PARK)
    await schedule.cancel_session(db, extra.id)
    assert extra.status == SESSION_CANCELLED
    assert await schedule.sessions_on(db, TODAY) == []


def _client(handler: httpx.MockTransport) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=handler)


async def test_forecast_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["start_date"] == "2026-11-26"
        return httpx.Response(
            200,
            json={
                "hourly": {
                    "time": ["2026-11-26T19:00", "2026-11-26T20:00"],
                    "temperature_2m": [10.0, 9.4],
                    "precipitation_probability": [10, 40],
                    "weather_code": [0, 61],
                }
            },
        )

    async with _client(httpx.MockTransport(handler)) as client:
        f = await fetch_forecast(client, 45.5, 9.2, datetime(2026, 11, 26, 20, 0, tzinfo=TZ))
    assert f is not None
    assert f.describe() == "🌧️ 9°C, pioggia 40%"


async def test_forecast_timeout_returns_none() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("boom", request=request)

    async with _client(httpx.MockTransport(handler)) as client:
        assert await fetch_forecast(client, 1, 1, datetime(2026, 11, 26, 20, tzinfo=TZ)) is None


def test_parse_dated_slot_and_edit() -> None:
    assert schedule.parse_dated_slot("28/11/2026 20:00-22:00 Parco Nord") == (
        date(2026, 11, 28), time(20, 0), time(22, 0), "Parco Nord",
    )  # fmt: skip
    assert schedule.parse_time_place("21:00-23:00") == (time(21, 0), time(23, 0), None)
    assert schedule.parse_time_place("21:00-23:00 Palazzetto") == (
        time(21, 0), time(23, 0), "Palazzetto",
    )  # fmt: skip


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("mar 20:00 Parco Nord", "serve inizio e fine"),
        ("mar 22:00-20:00 Parco Nord", "dopo l'inizio"),
        ("mar 20:00-20:00 Parco Nord", "dopo l'inizio"),
    ],
)
def test_slot_range_errors(text: str, message: str) -> None:
    with pytest.raises(schedule.ScheduleError, match=message):
        schedule.parse_slot(text)
    with pytest.raises(schedule.ScheduleError, match=message):
        schedule.parse_dated_slot(text.replace("mar", "28/11/2026"))
    with pytest.raises(schedule.ScheduleError, match=message):
        schedule.parse_time_place(text.removeprefix("mar ").removesuffix(" Parco Nord"))


async def test_end_time_flows_through_recurrence(db: AsyncSession) -> None:
    rec = await schedule.add_recurring(db, 1, time(20, 0), PARK, TODAY, end=time(22, 0))
    first, second = await schedule.upcoming(db, TODAY)
    assert first.end_time == second.end_time == time(22, 0)
    await schedule.edit_session(db, first.id, time(21, 0), None, end=time(23, 0))
    await schedule.update_recurring(db, rec.id, 1, time(20, 0), PARK, TODAY, end=time(22, 30))
    assert (first.start_time, first.end_time) == (time(21, 0), time(23, 0))  # modified: kept
    assert second.end_time == time(22, 30)
    (stored,) = await schedule.trainings_on(db, first.date, TODAY)
    assert stored.end_time == time(23, 0)
    (projected,) = await schedule.trainings_on(db, date(2026, 12, 22), TODAY)  # beyond horizon
    assert projected.end_time == time(22, 30)
    extra = await schedule.add_extra(db, TODAY, time(10, 0), PARK, end=time(12, 0))
    assert extra.end_time == time(12, 0)
