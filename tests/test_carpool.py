from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import make_player
from tests.test_field_attendance import _ctx
from ultimate_bot.config import TZ
from ultimate_bot.db.models import CarpoolRide, Player, TrainingSession
from ultimate_bot.features.carpool import jobs as carpool_jobs
from ultimate_bot.features.carpool import service as carpool
from ultimate_bot.features.carpool.service import RideResult
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.topics import service as topics

TODAY = date(2026, 11, 26)
START = time(19, 0)


async def _training(db: AsyncSession) -> TrainingSession:
    return await schedule.add_extra(db, TODAY, START, schedule.Place("Parco"))


async def _offer(
    db: AsyncSession, s: TrainingSession, driver: Player, seats: int = 2, at: time = time(18, 15)
) -> int:
    offer = await carpool.upsert_offer(db, s.id, driver.id, seats, "Piazza Roma", at)
    return offer.id


# --- validation ------------------------------------------------------------------


@pytest.mark.parametrize(("text", "expected"), [("18:15", time(18, 15)), ("8:05", time(8, 5))])
def test_departure_time_ok(text: str, expected: time) -> None:
    assert carpool.parse_departure_time(text, START) == expected


@pytest.mark.parametrize("bad", ["18.75", "25:00", "19:00", "19:30", ""])
def test_departure_time_rejected(bad: str) -> None:
    with pytest.raises(carpool.CarpoolError):
        carpool.parse_departure_time(bad, START)


@pytest.mark.parametrize("bad", ["", "   ", "x" * 101])
def test_place_rejected(bad: str) -> None:
    with pytest.raises(carpool.CarpoolError):
        carpool.validate_place(bad)


def test_place_trimmed() -> None:
    assert carpool.validate_place("  Piazza   Roma ") == "Piazza Roma"


@pytest.mark.parametrize("bad", [0, 9])
async def test_seats_out_of_range(db: AsyncSession, bad: int) -> None:
    s = await _training(db)
    driver = await make_player(db, 1)
    with pytest.raises(carpool.CarpoolError):
        await _offer(db, s, driver, seats=bad)


# --- offers and rides --------------------------------------------------------------


async def test_offer_replace_keeps_passengers_and_rejects_fewer_seats(db: AsyncSession) -> None:
    s = await _training(db)
    driver, a, b = [await make_player(db, i, f"P{i}") for i in (1, 2, 3)]
    offer_id = await _offer(db, s, driver, seats=3)
    assert await carpool.toggle_ride(db, offer_id, a.id) is RideResult.JOINED
    assert await carpool.toggle_ride(db, offer_id, b.id) is RideResult.JOINED
    with pytest.raises(carpool.CarpoolError):
        await _offer(db, s, driver, seats=1)
    assert await _offer(db, s, driver, seats=2, at=time(18, 30)) == offer_id
    (car,) = (await carpool.board(db, s)).cars
    assert car.offer.departure_time == time(18, 30)
    assert [p.id for p in car.passengers] == [a.id, b.id] and car.free == 0


async def test_join_leave_full_other_and_own_car(db: AsyncSession) -> None:
    s = await _training(db)
    d1, d2, a, b = [await make_player(db, i, f"P{i}") for i in (1, 2, 3, 4)]
    car1 = await _offer(db, s, d1, seats=1)
    car2 = await _offer(db, s, d2, seats=2)
    assert await carpool.toggle_ride(db, car1, a.id) is RideResult.JOINED
    assert await carpool.toggle_ride(db, car1, b.id) is RideResult.FULL
    assert await carpool.toggle_ride(db, car2, a.id) is RideResult.OTHER_CAR
    assert await carpool.toggle_ride(db, car1, d1.id) is RideResult.OWN_CAR
    assert await carpool.toggle_ride(db, car2, d1.id) is RideResult.OWN_CAR
    assert await carpool.toggle_ride(db, car1, a.id) is RideResult.LEFT
    assert await carpool.toggle_ride(db, car1, b.id) is RideResult.JOINED


async def test_offering_removes_driver_from_other_car(db: AsyncSession) -> None:
    s = await _training(db)
    d1, a = await make_player(db, 1), await make_player(db, 2, "Luca")
    car1 = await _offer(db, s, d1)
    await carpool.toggle_ride(db, car1, a.id)
    await _offer(db, s, a)
    cars = (await carpool.board(db, s)).cars
    assert all(not c.passengers for c in cars) and len(cars) == 2


async def test_one_car_per_passenger_enforced_by_db(db: AsyncSession) -> None:
    s = await _training(db)
    d1, d2, a = [await make_player(db, i, f"P{i}") for i in (1, 2, 3)]
    car1, car2 = await _offer(db, s, d1), await _offer(db, s, d2)
    db.add(CarpoolRide(session_id=s.id, passenger_id=a.id, offer_id=car1))
    await db.flush()
    db.add(CarpoolRide(session_id=s.id, passenger_id=a.id, offer_id=car2))
    with pytest.raises(IntegrityError):
        await db.flush()


async def test_withdraw_returns_passengers(db: AsyncSession) -> None:
    s = await _training(db)
    driver, a = await make_player(db, 1), await make_player(db, 2, "Luca")
    car = await _offer(db, s, driver)
    await carpool.toggle_ride(db, car, a.id)
    passengers = await carpool.withdraw(db, s.id, driver.id)
    assert passengers is not None and [p.id for p in passengers] == [a.id]
    assert (await carpool.board(db, s)).cars == []
    assert await carpool.withdraw(db, s.id, driver.id) is None
    assert await carpool.toggle_ride(db, car, a.id) is RideResult.GONE


async def test_release_absent_passenger_and_driver(db: AsyncSession) -> None:
    s = await _training(db)
    driver, a, b = [await make_player(db, i, f"P{i}") for i in (1, 2, 3)]
    car = await _offer(db, s, driver, seats=2)
    await carpool.toggle_ride(db, car, a.id)
    await carpool.toggle_ride(db, car, b.id)
    assert await carpool.release_absent(db, s.id, a.id) is None
    (only,) = (await carpool.board(db, s)).cars
    assert [p.id for p in only.passengers] == [b.id]
    notified = await carpool.release_absent(db, s.id, driver.id)
    assert notified is not None and [p.id for p in notified] == [b.id]
    assert (await carpool.board(db, s)).cars == []


async def test_clear_session(db: AsyncSession) -> None:
    s = await _training(db)
    driver, a = await make_player(db, 1), await make_player(db, 2, "Luca")
    await carpool.toggle_ride(db, await _offer(db, s, driver), a.id)
    await carpool.clear_session(db, s.id)
    assert (await carpool.board(db, s)).cars == []


async def test_board_sorted_by_departure(db: AsyncSession) -> None:
    s = await _training(db)
    late, early = await make_player(db, 1, "Late"), await make_player(db, 2, "Early")
    await _offer(db, s, late, at=time(18, 30))
    await _offer(db, s, early, at=time(18, 0))
    assert [c.driver.first_name for c in (await carpool.board(db, s)).cars] == ["Early", "Late"]


# --- time windows --------------------------------------------------------------------


async def test_is_open_and_publish_window(db: AsyncSession) -> None:
    s = await _training(db)
    before = datetime(2026, 11, 26, 18, 59, tzinfo=TZ)
    at_start = datetime(2026, 11, 26, 19, 0, tzinfo=TZ)
    early = datetime(2026, 11, 26, 6, 59, tzinfo=TZ)
    assert carpool.is_open(s, before) and not carpool.is_open(s, at_start)
    assert carpool.should_publish_now(s, before)
    assert not carpool.should_publish_now(s, early) and not carpool.should_publish_now(s, at_start)
    await schedule.cancel_session(db, s.id)
    assert not carpool.is_open(s, before)


async def test_needing_message(db: AsyncSession) -> None:
    s = await _training(db)
    assert [x.id for x in await carpool.needing_message(db, TODAY)] == [s.id]
    s.carpool_message_id = 42
    await db.flush()
    assert await carpool.needing_message(db, TODAY) == []
    assert [x.id for x in await carpool.published_on(db, TODAY)] == [s.id]


# --- rendering and message lifecycle (fake bot) ------------------------------------------


@dataclass
class _Msg:
    message_id: int


@dataclass
class FakeBot:
    username: str = "team_bot"
    sent: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    edits: list[tuple[str, Any]] = field(default_factory=list)

    async def send_message(self, chat_id: int, text: str, **kw: Any) -> _Msg:
        self.sent.append((text, kw))
        return _Msg(100 + len(self.sent))

    async def edit_message_text(
        self, text: str, chat_id: int, message_id: int, reply_markup: Any = None
    ) -> None:
        self.edits.append((text, reply_markup))


@dataclass
class FakeJobQueue:
    jobs: list[tuple[str, datetime]] = field(default_factory=list)

    def get_jobs_by_name(self, name: str) -> list[Any]:
        return []

    def run_once(self, callback: Any, when: datetime, data: Any, name: str) -> None:
        self.jobs.append((name, when))


BEFORE = datetime(2026, 11, 26, 10, 0, tzinfo=TZ)


async def test_render_escapes_and_lists_cars(db: AsyncSession) -> None:
    s = await _training(db)
    driver = await make_player(db, 1, "<b>Ugo</b>")
    a = await make_player(db, 2, "Luca")
    offer = await carpool.upsert_offer(db, s.id, driver.id, 3, "Bar <i>Sport</i>", time(18, 15))
    await carpool.toggle_ride(db, offer.id, a.id)
    text, keyboard = carpool_jobs.render(await carpool.board(db, s), BEFORE, "team_bot")
    assert "&lt;b&gt;Ugo&lt;/b&gt;" in text and "Bar &lt;i&gt;Sport&lt;/i&gt;" in text
    assert "18:15" in text and "2/3 liberi" in text and "Luca" in text
    assert keyboard is not None
    buttons = [b for row in keyboard.inline_keyboard for b in row]
    assert buttons[0].callback_data == f"cp:j:{offer.id}"
    assert buttons[1].url == f"https://t.me/team_bot?start=cp_{s.id}"
    assert all(len((b.callback_data or "").encode()) <= 64 for b in buttons)


async def test_render_closed_and_cancelled_have_no_keyboard(db: AsyncSession) -> None:
    s = await _training(db)
    after = datetime(2026, 11, 26, 19, 0, tzinfo=TZ)
    text, keyboard = carpool_jobs.render(await carpool.board(db, s), after, "b")
    assert keyboard is None and "chiusi" in text
    await schedule.cancel_session(db, s.id)
    text, keyboard = carpool_jobs.render(await carpool.board(db, s), BEFORE, "b")
    assert keyboard is None and "annullato" in text


async def test_publish_refresh_and_absent_driver(monkeypatch: Any) -> None:
    ctx, maker = await _ctx()
    monkeypatch.setattr(carpool_jobs, "now", lambda: BEFORE)
    async with maker.begin() as db:
        await topics.set_topic(db, topics.PASSAGGI, 12)
        s = await _training(db)
        driver = await make_player(db, 1, "Ugo")
        a = await make_player(db, 2, "Luca")
    bot: Any = FakeBot()
    jq: Any = FakeJobQueue()

    async with maker() as db:
        assert [x.id for x in await carpool.needing_message(db, TODAY)] == [s.id]
    assert await carpool_jobs.publish(ctx, bot, jq, s.id)
    assert not await carpool_jobs.publish(ctx, bot, jq, s.id)  # only once
    assert bot.sent[0][1]["message_thread_id"] == 12
    assert jq.jobs == [(f"carpool-close-{s.id}", datetime(2026, 11, 26, 19, 0, tzinfo=TZ))]

    async with maker.begin() as db:
        offer = await carpool.upsert_offer(db, s.id, driver.id, 2, "Piazza", time(18, 0))
        await carpool.toggle_ride(db, offer.id, a.id)
    await carpool_jobs.refresh(ctx, bot, s.id)
    assert "Ugo" in bot.edits[-1][0]

    await carpool_jobs.on_absent(ctx, bot, s.id, driver.id)
    assert "Nessuna auto" in bot.edits[-1][0]
    notice, kw = bot.sent[-1]
    assert "ritirato" in notice and "tg://user?id=2" in notice and kw["message_thread_id"] == 12


async def test_publish_skipped_without_topic(monkeypatch: Any) -> None:
    ctx, maker = await _ctx()
    monkeypatch.setattr(carpool_jobs, "now", lambda: BEFORE)
    async with maker.begin() as db:
        s = await _training(db)
    bot: Any = FakeBot()
    assert not await carpool_jobs.publish(ctx, bot, FakeJobQueue(), s.id)
    assert bot.sent == []


async def test_cancel_and_same_day_extra_hooks(monkeypatch: Any) -> None:
    ctx, maker = await _ctx()
    monkeypatch.setattr(carpool_jobs, "now", lambda: BEFORE)
    async with maker.begin() as db:
        await topics.set_topic(db, topics.PASSAGGI, 12)
        s = await _training(db)
        driver = await make_player(db, 1, "Ugo")
    bot: Any = FakeBot()
    jq: Any = FakeJobQueue()

    await carpool_jobs.on_created_or_edited(ctx, bot, jq, s.id)  # extra created at 10:00
    assert len(bot.sent) == 1
    await carpool_jobs.on_created_or_edited(ctx, bot, jq, s.id)  # later edit: refresh only
    assert len(bot.sent) == 1 and len(bot.edits) == 1 and len(jq.jobs) == 2

    async with maker.begin() as db:
        await carpool.upsert_offer(db, s.id, driver.id, 2, "Piazza", time(18, 0))
        await schedule.cancel_session(db, s.id)
    await carpool_jobs.on_cancelled(ctx, bot, s.id)
    text, keyboard = bot.edits[-1]
    assert "annullato" in text and keyboard is None
    async with maker() as db:
        training = await db.get(TrainingSession, s.id)
        assert training is not None and (await carpool.board(db, training)).cars == []


async def test_render_header_with_and_without_end(db: AsyncSession) -> None:
    s = await _training(db)
    text, _ = carpool_jobs.render(await carpool.board(db, s), BEFORE, "b")
    assert "ore 19:00\n" in text
    s.end_time = time(21, 0)
    text, _ = carpool_jobs.render(await carpool.board(db, s), BEFORE, "b")
    assert "ore 19:00–21:00" in text


def test_poll_question_shows_range() -> None:
    from ultimate_bot.features.field_attendance.jobs import poll_question

    s = TrainingSession(
        date=TODAY, start_time=time(20, 0), end_time=time(22, 0), location_name="Parco"
    )
    assert poll_question(s) == "Allenamento 26/11 ore 20:00–22:00 – Parco"
    s.end_time = None
    assert poll_question(s) == "Allenamento 26/11 ore 20:00 – Parco"


def test_button_id_parses_two_part_prefix() -> None:
    from ultimate_bot.features.carpool.handlers import button_id

    assert button_id("cp:j:1") == 1
    assert button_id("cp:w:57") == 57
