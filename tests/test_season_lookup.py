from collections.abc import Callable
from datetime import date, time, timedelta

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.features.schedule import service as schedule

TODAY = date(2026, 11, 26)  # Thursday
PARK = schedule.Place("Parco Nord", 45.5, 9.2)
TUESDAY = 1


async def _dates(db: AsyncSession) -> list[date]:
    return [s.date for s in await schedule.upcoming(db, TODAY, limit=100)]


# --- season --------------------------------------------------------------------


async def test_no_season_keeps_behaviour(db: AsyncSession) -> None:
    await schedule.add_recurring(db, TUESDAY, time(20, 0), PARK, TODAY)
    assert await _dates(db) == [date(2026, 12, 1), date(2026, 12, 8)]
    assert schedule.in_season(None, date(2099, 1, 1))


async def test_end_before_start_rejected(db: AsyncSession) -> None:
    with pytest.raises(schedule.ScheduleError):
        await schedule.set_season(db, date(2027, 6, 30), date(2026, 9, 1), TODAY)
    assert await schedule.get_season(db) is None


async def test_shortened_season_removes_sessions_without_poll(db: AsyncSession) -> None:
    await schedule.add_recurring(db, TUESDAY, time(20, 0), PARK, TODAY)
    _first, second = await schedule.upcoming(db, TODAY)
    second.poll_id = "p"  # a poll already sent keeps the session
    await db.flush()
    await schedule.set_season(db, date(2026, 9, 1), date(2026, 11, 30), TODAY)
    assert await _dates(db) == [date(2026, 12, 8)]
    # A second call replaces the season.
    await schedule.set_season(db, date(2026, 9, 1), date(2027, 6, 30), TODAY)
    season = await schedule.get_season(db)
    assert season is not None and season.end_date == date(2027, 6, 30)
    assert await _dates(db) == [date(2026, 12, 1), date(2026, 12, 8)]


async def test_past_sessions_kept(db: AsyncSession) -> None:
    await schedule.add_recurring(db, TUESDAY, time(20, 0), PARK, TODAY - timedelta(days=7))
    await schedule.set_season(db, date(2026, 12, 1), date(2027, 6, 30), TODAY)
    past = await schedule.trainings_on(db, date(2026, 11, 24), TODAY)
    assert [p.location_name for p in past] == ["Parco Nord"]


async def test_materialization_starts_at_season_start(db: AsyncSession) -> None:
    await schedule.set_season(db, date(2026, 12, 5), date(2027, 6, 30), TODAY)
    await schedule.add_recurring(db, TUESDAY, time(20, 0), PARK, TODAY)
    assert await _dates(db) == [date(2026, 12, 8)]


async def test_extra_outside_season(db: AsyncSession) -> None:
    await schedule.set_season(db, date(2026, 9, 1), date(2026, 11, 30), TODAY)
    await schedule.add_extra(db, date(2026, 12, 15), time(10, 0), PARK)
    assert await _dates(db) == [date(2026, 12, 15)]


# --- lookup ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("arg", "expected"),
    [
        ("oggi", TODAY),
        ("Domani", TODAY + timedelta(days=1)),
        ("02/12/26", date(2026, 12, 2)),
        ("02/12/2026", date(2026, 12, 2)),
        ("31/02/2027", None),
        ("sabato", None),
        ("", None),
    ],
)
def test_parse_lookup_day(arg: str, expected: date | None) -> None:
    assert schedule.parse_lookup_day(arg, TODAY) == expected


async def test_lookup_cancelled_modified_and_beyond_horizon(db: AsyncSession) -> None:
    await schedule.add_recurring(db, TUESDAY, time(20, 0), PARK, TODAY)
    first, second = await schedule.upcoming(db, TODAY)
    await schedule.cancel_session(db, first.id)
    await schedule.edit_session(db, second.id, time(21, 0), None)

    (cancelled,) = await schedule.trainings_on(db, first.date, TODAY)
    assert cancelled.cancelled
    (moved,) = await schedule.trainings_on(db, second.date, TODAY)
    assert moved.start_time == time(21, 0)  # stored session wins over the recurrence
    (far,) = await schedule.trainings_on(db, date(2026, 12, 22), TODAY)  # beyond 14 days
    assert far.start_time == time(20, 0) and far.lat == 45.5
    assert await schedule.trainings_on(db, date(2026, 12, 23), TODAY) == []


async def test_lookup_after_season_end(db: AsyncSession) -> None:
    await schedule.add_recurring(db, TUESDAY, time(20, 0), PARK, TODAY)
    await schedule.set_season(db, date(2026, 9, 1), date(2026, 12, 31), TODAY)
    assert await schedule.trainings_on(db, date(2027, 1, 5), TODAY) == []
    assert len(await schedule.trainings_on(db, date(2026, 12, 29), TODAY)) == 1


# --- Google Maps links -------------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "https://www.google.com/maps/place/Parco+Nord/@45.52,9.20,17z/"
            "data=!3m1!4b1!4m6!3m5!1s0x0:0x0!8m2!3d45.5279!4d9.2019",
            (45.5279, 9.2019),
        ),
        ("https://www.google.com/maps/search/?api=1&query=45.46,9.19", (45.46, 9.19)),
        ("https://maps.google.it/?q=45.46,+9.19", (45.46, 9.19)),
        ("https://www.google.com/maps/@45.5279,9.2019,15z", (45.5279, 9.2019)),
        ("https://www.google.com/maps/place/45.46,9.19/", (45.46, 9.19)),
        (
            "https://consent.google.com/ml?continue=https://www.google.com/maps/place/X/"
            "%4045.1,9.1,17z%2Fdata%3D!3d45.12!4d9.13&gl=IT",
            (45.12, 9.13),
        ),
        ("https://www.google.com/maps/place/Parco+Nord", None),
        ("https://www.google.com/maps/@95.0,9.0,15z", None),
    ],
)
def test_coords_from_maps_url(url: str, expected: tuple[float, float] | None) -> None:
    assert schedule.coords_from_maps_url(url) == expected


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_resolve_short_link_follows_redirect() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "maps.app.goo.gl":
            return httpx.Response(
                302, headers={"Location": "https://www.google.com/maps/@45.5,9.2,15z"}
            )
        return httpx.Response(200, text="<html/>")

    async with _client(handler) as http:
        assert await schedule.resolve_maps_link(http, "https://maps.app.goo.gl/abc") == (45.5, 9.2)


async def test_resolve_long_link_makes_no_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    async with _client(handler) as http:
        coords = await schedule.resolve_maps_link(http, "https://www.google.it/maps/@45.5,9.2,15z")
        assert coords == (45.5, 9.2)


async def test_resolve_timeout_and_foreign_host() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "maps.app.goo.gl":
            raise httpx.ConnectTimeout("slow", request=request)
        raise AssertionError("no request expected")

    async with _client(handler) as http:
        with pytest.raises(schedule.ScheduleError):
            await schedule.resolve_maps_link(http, "https://maps.app.goo.gl/abc")
        for bad in (
            "https://evil.example/maps/@45.5,9.2,15z",
            "http://www.google.com/maps/@45.5,9.2,15z",
            "https://google.evil.com/@45.5,9.2",
            "https://goo.gl/other",
        ):
            with pytest.raises(schedule.ScheduleError):
                await schedule.resolve_maps_link(http, bad)


# --- /allenamento message --------------------------------------------------------


def test_format_lookup() -> None:
    from ultimate_bot.features.schedule.handlers import LOOKUP_USAGE, format_lookup

    day = date(2026, 12, 1)
    assert format_lookup(day, []) == "🥏 Nessun allenamento mar 01/12/2026."
    text = format_lookup(
        day,
        [
            schedule.Planned(time(20, 0), "Parco <Nord>", 45.5, 9.2, end_time=time(22, 0)),
            schedule.Planned(time(21, 0), "Palestra", None, None, cancelled=True),
        ],
    )
    assert "Parco &lt;Nord&gt;" in text
    assert 'href="https://www.google.com/maps/search/?api=1&query=45.5,9.2"' in text
    assert "🕗 20:00–22:00 · 📍" in text
    assert "<s>🕗 21:00 · 📍 Palestra</s> ❌ annullato" in text  # no end: start only
    for form in ("oggi", "domani", "dd/mm/yy", "dd/mm/yyyy"):
        assert f"/allenamento {form}" in LOOKUP_USAGE
