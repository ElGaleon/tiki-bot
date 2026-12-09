from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any

import httpx
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tests.conftest import make_player
from ultimate_bot.config import TZ, Settings
from ultimate_bot.core.auth import AdminCache
from ultimate_bot.core.types import AppContext
from ultimate_bot.db.base import Base, create_engine, create_sessionmaker
from ultimate_bot.db.models import TrainingSession
from ultimate_bot.features.field_attendance import jobs
from ultimate_bot.features.field_attendance import service as attendance
from ultimate_bot.features.pastry import service as pastry
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.topics import service as topics

TODAY = date(2026, 11, 26)


async def _training(db: AsyncSession, poll_id: str = "p1") -> TrainingSession:
    s = await schedule.add_extra(db, TODAY, time(20, 0), schedule.Place("Parco"))
    s.poll_id = poll_id
    await db.flush()
    return s


async def test_answer_change_and_retract(db: AsyncSession) -> None:
    s = await _training(db)
    p = await make_player(db, 1)
    assert await attendance.record_poll_answer(db, s, p.id, [0])
    assert await attendance.present_ids(db, s.id) == {p.id}
    await attendance.record_poll_answer(db, s, p.id, [1])
    assert await attendance.present_ids(db, s.id) == set()
    await attendance.record_poll_answer(db, s, p.id, [])
    assert [x.id for x in await attendance.non_voters(db, s.id)] == [p.id]


async def test_admin_override_wins_and_closed_poll_ignored(db: AsyncSession) -> None:
    s = await _training(db)
    p = await make_player(db, 1)
    assert await attendance.toggle_admin(db, s.id, p.id, admin_user_id=99) is True
    assert not await attendance.record_poll_answer(db, s, p.id, [1])
    assert await attendance.present_ids(db, s.id) == {p.id}

    other = await make_player(db, 2, "Luca")
    s.poll_closed = True
    assert not await attendance.record_poll_answer(db, s, other.id, [0])
    # Admin can still correct after closing.
    assert await attendance.toggle_admin(db, s.id, other.id, admin_user_id=99) is True


async def test_non_voters_only_registered(db: AsyncSession) -> None:
    s = await _training(db)
    voted = await make_player(db, 1)
    silent = await make_player(db, 2, "Luca")
    await make_player(db, 3, "Anon", registered=False)
    await attendance.record_poll_answer(db, s, voted.id, [0])
    assert [p.id for p in await attendance.non_voters(db, s.id)] == [silent.id]


# --- jobs with a fake bot ------------------------------------------------------


@dataclass
class _Poll:
    id: str


@dataclass
class _Msg:
    message_id: int
    poll: _Poll | None = None


@dataclass
class FakeBot:
    sent: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    stopped: list[int] = field(default_factory=list)

    async def send_message(self, chat_id: int, text: str, **kw: Any) -> _Msg:
        self.sent.append((text, kw))
        return _Msg(len(self.sent))

    async def send_poll(self, chat_id: int, question: str, options: list[str], **kw: Any) -> _Msg:
        self.sent.append((question, kw))
        return _Msg(len(self.sent), _Poll(f"poll{len(self.sent)}"))

    async def stop_poll(self, chat_id: int, message_id: int) -> None:
        self.stopped.append(message_id)

    async def pin_chat_message(self, chat_id: int, message_id: int, **kw: Any) -> None:
        pass

    async def unpin_chat_message(self, chat_id: int, message_id: int) -> None:
        pass


async def _ctx() -> tuple[AppContext, async_sessionmaker[AsyncSession]]:
    engine = create_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = create_sessionmaker(engine)
    ctx = AppContext(
        settings=Settings(bot_token=SecretStr("1:x"), group_chat_id=-100, _env_file=None),
        db=maker,
        admins=AdminCache(-100),
        http=httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(500))),
    )
    return ctx, maker


async def test_publish_poll_with_pastry_and_close(monkeypatch: Any) -> None:
    ctx, maker = await _ctx()
    async with maker.begin() as db:
        await topics.set_topic(db, topics.CAMPO, 11)
        p = await make_player(db, 1, birthdate=date(1998, 3, 15))
        await pastry.add_birthday(db, p.id, TODAY)
        s = await schedule.add_extra(db, TODAY, time(20, 0), schedule.Place("Parco", 45.0, 9.0))
    bot: Any = FakeBot()

    assert await jobs.publish_poll(ctx, bot, s.id)
    info, info_kw = bot.sent[0]
    assert "Parco" in info and "Paste" in info and "compleanno" in info
    assert "pioggia" not in info  # weather failed -> message still sent
    assert info_kw["message_thread_id"] == 11
    assert not await jobs.publish_poll(ctx, bot, s.id)  # no duplicate poll

    monkeypatch.setattr(jobs, "now", lambda: datetime(2026, 11, 26, 16, 0, tzinfo=TZ))
    await jobs.close_due_polls(ctx, bot)
    assert bot.stopped == [2]
    async with maker() as db:
        stored = await db.get(TrainingSession, s.id)
        assert stored is not None and stored.poll_closed and stored.poll_id == "poll2"
    await ctx.http.aclose()


async def test_catch_up_sends_missing_poll_in_window(monkeypatch: Any) -> None:
    ctx, maker = await _ctx()
    async with maker.begin() as db:
        await topics.set_topic(db, topics.CAMPO, None)
        await schedule.add_extra(db, TODAY, time(20, 0), schedule.Place("Parco"))
    bot: Any = FakeBot()
    at_nine = datetime(2026, 11, 26, 9, 0, tzinfo=TZ)
    monkeypatch.setattr(jobs, "now", lambda: at_nine)
    monkeypatch.setattr(jobs, "today", lambda: TODAY)
    await jobs.catch_up(ctx, bot)
    assert len(bot.sent) == 2 and bot.stopped == []
    await ctx.http.aclose()


async def test_missing_topic_skips_poll() -> None:
    ctx, maker = await _ctx()
    async with maker.begin() as db:
        s = await schedule.add_extra(db, TODAY, time(20, 0), schedule.Place("Parco"))
    bot: Any = FakeBot()
    assert not await jobs.publish_poll(ctx, bot, s.id)
    assert bot.sent == []
    await ctx.http.aclose()
