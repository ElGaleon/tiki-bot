"""Scenario harness: the real Application, a fake Bot API, a frozen Rome clock."""

import itertools
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import httpx
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from telegram import Update

from tests.scenarios.fake_telegram import FakeTelegram, Sent
from ultimate_bot.app import build_application
from ultimate_bot.config import (
    CARPOOL_OPEN_AT,
    MATERIALIZE_AT,
    POLL_CLOSE_AT,
    POLL_OPEN_AT,
    POLL_PING_AT,
    TZ,
    Settings,
)
from ultimate_bot.core.auth import AdminCache
from ultimate_bot.core.types import APP_KEY, App, AppContext
from ultimate_bot.db.base import Base
from ultimate_bot.db.models import FieldAttendance, GymCheckin, Player, Topic, TrainingSession

GROUP_ID = -100777
OTHER_GROUP_ID = -100888
THREADS = {"campo": 11, "palestra": 12, "generale": 13, "passaggi": 14}


@dataclass(frozen=True)
class User:
    id: int
    first_name: str
    last_name: str = ""
    username: str = ""

    def json(self) -> dict[str, Any]:
        data: dict[str, Any] = {"id": self.id, "is_bot": False, "first_name": self.first_name}
        if self.last_name:
            data["last_name"] = self.last_name
        if self.username:
            data["username"] = self.username
        return data


ADMIN = User(1, "Ada", "Coach")
MARIO = User(2, "Mario", "Rossi")
LUCA = User(3, "Luca", "Bianchi")
GIULIA = User(4, "Giulia", "Verdi")
STRANGER = User(5, "Ugo", "Sconosciuto")
OWNER = User(6, "Chris", "Creatore")  # the bot creator: OWNER_USER_ID


class Clock:
    def __init__(self, start: datetime) -> None:
        self.current = start

    def now(self) -> datetime:
        return self.current

    def ts(self) -> int:
        return int(self.current.timestamp())


def frozen_datetime(clock: Clock) -> type[datetime]:
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> "FrozenDatetime":  # type: ignore[override]
            current = clock.now()
            moment = current.astimezone(tz) if tz is not None else current.replace(tzinfo=None)
            return cls.fromtimestamp(moment.timestamp(), tz) if tz else cls(*moment.timetuple()[:6])

    return FrozenDatetime


HttpHandler = Callable[[httpx.Request], httpx.Response]


def _no_external_http(request: httpx.Request) -> httpx.Response:
    return httpx.Response(503, text="external HTTP disabled in scenarios")


class World:
    def __init__(self, tmp_path: Path, clock: Clock) -> None:
        self.tmp_path = tmp_path
        self.clock = clock
        chats: dict[int, dict[str, Any]] = {
            GROUP_ID: {"id": GROUP_ID, "type": "supergroup", "title": "Squadra", "is_forum": True},
            OTHER_GROUP_ID: {"id": OTHER_GROUP_ID, "type": "supergroup", "title": "Altro"},
        }
        for u in (ADMIN, MARIO, LUCA, GIULIA, STRANGER, OWNER):
            chats[u.id] = {"id": u.id, "type": "private", "first_name": u.first_name}
        self.tg = FakeTelegram(clock.ts, chats)
        self.tg.admins = [ADMIN.json()]
        self.http_handler: HttpHandler = _no_external_http
        self._update_ids = itertools.count(1)
        self._callback_ids = itertools.count(1)
        self.app: App
        self.ctx: AppContext

    # --- lifecycle ---------------------------------------------------------------------------

    @property
    def db_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.tmp_path / 'bot.db'}"

    async def start(self, *, create_schema: bool = True) -> None:
        settings = Settings(
            bot_token=SecretStr("123456:TEST"),
            group_chat_id=GROUP_ID,
            database_url=self.db_url,
            owner_user_id=OWNER.id,
            _env_file=None,
        )
        self.app = build_application(settings, request=self.tg)
        self.ctx = self.app.bot_data[APP_KEY]
        await self.ctx.http.aclose()
        self.ctx.http = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: self.http_handler(r))
        )
        self.ctx.admins = AdminCache(GROUP_ID, clock=lambda: float(self.clock.ts()))
        if create_schema:
            engine = self.ctx.db.kw["bind"]
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        await self.app.initialize()

    async def stop(self) -> None:
        await self.ctx.http.aclose()
        await self.app.shutdown()
        await self.ctx.db.kw["bind"].dispose()

    async def restart(self) -> None:
        """New process on the same DB and the same Telegram, then the startup catch-ups."""
        await self.stop()
        await self.start(create_schema=False)
        await self.run_job("poll_catch_up")
        await self.run_job("carpool_catch_up")

    @property
    def db(self) -> async_sessionmaker[AsyncSession]:
        return self.ctx.db

    # --- clock and jobs ---------------------------------------------------------------

    def at(self, when: str | datetime) -> None:
        moment = datetime.strptime(when, "%Y-%m-%d %H:%M") if isinstance(when, str) else when
        self.clock.current = moment.replace(tzinfo=TZ) if moment.tzinfo is None else moment

    def at_time(self, t: time, day: date | None = None) -> None:
        self.at(datetime.combine(day or self.clock.current.date(), t))

    async def run_job(self, name: str) -> None:
        jq = self.app.job_queue
        assert jq is not None
        jobs = jq.get_jobs_by_name(name)
        assert jobs, f"no job named {name!r}: {[j.name for j in jq.jobs()]}"
        for job in jobs:
            await job.run(self.app)

    def has_job(self, name: str) -> bool:
        jq = self.app.job_queue
        assert jq is not None
        return bool(jq.get_jobs_by_name(name))

    async def materialize(self, day: date) -> None:
        self.at_time(MATERIALIZE_AT, day)
        await self.run_job("materialize")

    async def open_day(self, day: date) -> None:
        """The poll at 16:00 the day before, then 00:05 planning and the 07:00 carpool message."""
        self.at_time(POLL_OPEN_AT, day - timedelta(days=1))
        await self.run_job("poll_open")
        await self.materialize(day)
        self.at_time(CARPOOL_OPEN_AT, day)
        await self.run_job("carpool_open")

    async def ping(self) -> None:
        self.at_time(POLL_PING_AT)
        await self.run_job("poll_ping")

    async def close_poll(self) -> None:
        self.at_time(POLL_CLOSE_AT)
        await self.run_job("poll_close")

    async def start_training(self, session_id: int) -> None:
        training = await self.session(session_id)
        self.at(datetime.combine(training.date, training.start_time))
        await self.run_job(f"carpool-close-{session_id}")

    # --- updates ---------------------------------------------------------------------------

    async def _process(self, payload: dict[str, Any]) -> None:
        payload["update_id"] = next(self._update_ids)
        await self.app.process_update(Update.de_json(payload, self.app.bot))

    def _message(
        self, user: User, chat: str | int, thread: int | str | None, **content: Any
    ) -> dict[str, Any]:
        chat_id = user.id if chat == "private" else GROUP_ID if chat == "group" else int(chat)
        data: dict[str, Any] = {
            "message_id": self.tg.new_message_id(),
            "date": self.clock.ts(),
            "chat": self.tg.chats[chat_id],
            "from": user.json(),
            **content,
        }
        thread_id = THREADS[thread] if isinstance(thread, str) else thread
        if thread_id is not None:
            data["message_thread_id"] = thread_id
            data["is_topic_message"] = True
        return data

    async def say(
        self, user: User, text: str, chat: str | int = "private", thread: int | str | None = None
    ) -> None:
        content: dict[str, Any] = {"text": text}
        if text.startswith("/"):
            command = text.split()[0]
            content["entities"] = [{"type": "bot_command", "offset": 0, "length": len(command)}]
        await self._process({"message": self._message(user, chat, thread, **content)})

    async def location(self, user: User, lat: float, lon: float) -> None:
        loc = {"latitude": lat, "longitude": lon}
        await self._process({"message": self._message(user, "private", None, location=loc)})

    async def photo(
        self,
        user: User,
        thread: int | str | None = "palestra",
        *,
        forwarded: bool = False,
        caption: str = "",
        tags: tuple[User, ...] = (),
    ) -> int:
        """`caption` words starting with "@" become @username mentions; `tags` are appended as
        mentions of users without a username (text_mention)."""
        content: dict[str, Any] = {
            "photo": [{"file_id": "f", "file_unique_id": "u", "width": 10, "height": 10}]
        }
        entities: list[dict[str, Any]] = []
        offset = 0
        for word in caption.split(" "):
            if word.startswith("@"):
                entities.append({"type": "mention", "offset": offset, "length": len(word)})
            offset += len(word) + 1
        for tagged in tags:
            caption += f" {tagged.first_name}"
            entities.append(
                {
                    "type": "text_mention",
                    "offset": len(caption) - len(tagged.first_name),
                    "length": len(tagged.first_name),
                    "user": tagged.json(),
                }
            )
        if caption:
            content["caption"] = caption
            content["caption_entities"] = entities
        if forwarded:
            content["forward_origin"] = {
                "type": "user", "date": self.clock.ts(), "sender_user": LUCA.json()
            }  # fmt: skip
        message = self._message(user, "group", thread, **content)
        await self._process({"message": message})
        return int(message["message_id"])

    async def document(
        self, user: User, file_name: str, mime_type: str, content: bytes = b""
    ) -> None:
        """Send a file in private chat; its Telegram file id is `id:<file_name>`."""
        file_id = f"id:{file_name}"
        self.tg.files[file_id] = content
        doc = {
            "file_id": file_id,
            "file_unique_id": file_name,
            "file_name": file_name,
            "mime_type": mime_type,
            "file_size": len(content),
        }
        await self._process({"message": self._message(user, "private", None, document=doc)})

    async def join_request(self, user: User, chat_id: int = GROUP_ID) -> None:
        self.tg.join_requests.add(user.id)
        request = {
            "chat": self.tg.chats[chat_id],
            "from": user.json(),
            "user_chat_id": user.id,
            "date": self.clock.ts(),
        }
        await self._process({"chat_join_request": request})

    async def vote(self, user: User, session_id: int, options: list[int]) -> None:
        training = await self.session(session_id)
        assert training.poll_id is not None, "no poll for this session"
        answer = {
            "poll_id": training.poll_id,
            "user": user.json(),
            "option_ids": options,
            "option_persistent_ids": [str(o) for o in options],
        }
        await self._process({"poll_answer": answer})

    async def present(self, user: User, session_id: int) -> None:
        await self.vote(user, session_id, [0])

    async def absent(self, user: User, session_id: int) -> None:
        await self.vote(user, session_id, [1])

    async def click(self, user: User, label: str, on: Sent) -> None:
        """Press the button whose text contains `label` on a message the bot really sent."""
        matches = [b for b in on.buttons() if label in b["text"]]
        assert len(matches) == 1, f"button {label!r} not unique/found in {on.labels()}"
        button = matches[0]
        if "url" in button:
            payload = button["url"].split("?start=", 1)[1]
            await self.say(user, f"/start {payload}")
            return
        query = {
            "id": str(next(self._callback_ids)),
            "from": user.json(),
            "chat_instance": "ci",
            "data": button["callback_data"],
            "message": self.tg.message_json(on),
        }
        await self._process({"callback_query": query})

    # --- reading state ---------------------------------------------------------------------

    def private(self, user: User) -> list[Sent]:
        return self.tg.sent(user.id)

    def last_private(self, user: User) -> Sent:
        return self.tg.last(user.id)

    def topic(self, name: str) -> list[Sent]:
        return self.tg.sent(GROUP_ID, THREADS[name])

    def last_alert(self) -> str:
        alerts = self.tg.alerts()
        assert alerts, "no callback answer"
        return alerts[-1]

    async def session(self, session_id: int) -> TrainingSession:
        async with self.db() as db:
            training = await db.get(TrainingSession, session_id)
        assert training is not None
        return training

    async def sessions_on(self, day: date) -> list[TrainingSession]:
        from sqlalchemy import select

        async with self.db() as db:
            result = await db.execute(
                select(TrainingSession)
                .where(TrainingSession.date == day)
                .order_by(TrainingSession.start_time)
            )
            return list(result.scalars())

    async def player(self, user: User) -> Player | None:
        from sqlalchemy import select

        async with self.db() as db:
            result = await db.execute(select(Player).where(Player.telegram_user_id == user.id))
            return result.scalar_one_or_none()

    async def presence(self, session_id: int) -> dict[str, bool]:
        """First name -> present, for every stored answer of a session."""
        from sqlalchemy import select

        async with self.db() as db:
            result = await db.execute(
                select(Player.first_name, FieldAttendance.present)
                .join(Player, Player.id == FieldAttendance.player_id)
                .where(FieldAttendance.session_id == session_id)
            )
            return {name: present for name, present in result.all()}

    async def gym_days(self, user: User) -> list[date]:
        from sqlalchemy import select

        async with self.db() as db:
            result = await db.execute(
                select(GymCheckin.date)
                .join(Player, Player.id == GymCheckin.player_id)
                .where(Player.telegram_user_id == user.id)
                .order_by(GymCheckin.date)
            )
            return list(result.scalars())

    async def topic_thread(self, role: str) -> int | None:
        async with self.db() as db:
            topic = await db.get(Topic, role)
        return None if topic is None else (topic.thread_id or 0)

    async def only_session(self, day: date) -> TrainingSession:
        (training,) = await self.sessions_on(day)
        return training

    # --- high-level setup through the real handlers ---------------------------------------

    async def setup_topics(self) -> None:
        for role, thread in THREADS.items():
            await self.say(ADMIN, f"/imposta_topic {role}", chat="group", thread=thread)

    async def register(
        self,
        user: User,
        first: str | None = None,
        last: str | None = None,
        birth: str = "15/03/1998",
        staff: bool = False,
    ) -> None:
        await self.say(user, "/registrami")
        await self.say(user, first or user.first_name)
        await self.say(user, last or user.last_name or "X")
        await self.say(user, birth)
        await self.click(user, "Sì" if staff else "No", self.last_private(user))

    async def add_recurring(self, slot: str, place: str = "45.5,9.2") -> None:
        await self.say(ADMIN, "/ricorrenti")
        await self.click(ADMIN, "Aggiungi", self.last_private(ADMIN))
        await self.say(ADMIN, slot)
        await self.say(ADMIN, place)

    async def add_extra(self, slot: str, place: str = "45.5,9.2") -> None:
        await self.say(ADMIN, "/allenamento_extra")
        await self.say(ADMIN, slot)
        await self.say(ADMIN, place)

    async def edit_session(self, label: str, text: str, place: str | None = None) -> None:
        await self.say(ADMIN, "/modifica_allenamento")
        await self.click(ADMIN, label, self.last_private(ADMIN))
        await self.say(ADMIN, text)
        if place is not None:
            await self.say(ADMIN, place)

    async def cancel_session(self, label: str) -> None:
        await self.say(ADMIN, "/annulla_allenamento")
        await self.click(ADMIN, label, self.last_private(ADMIN))
        await self.click(ADMIN, "Sì, annulla", self.last_private(ADMIN))

    def board(self) -> Sent:
        """The carpool message (not the withdraw notices) in the passaggi topic."""
        boards = [m for m in self.topic("passaggi") if "Passaggi</b> ·" in m.text]
        assert boards, "no carpool message published"
        return boards[-1]

    async def offer_ride(
        self, user: User, seats: int, place: str, departure: str, *, shower: bool = False
    ) -> None:
        await self.click(user, "Offro passaggio", self.board())
        await self.click(user, str(seats), self.last_private(user))
        await self.click(user, "Sì, doccia" if shower else "niente doccia", self.last_private(user))
        await self.say(user, place)
        await self.say(user, departure)

    async def request_ride(self, user: User, place: str) -> None:
        await self.click(user, "Cerco passaggio", self.board())
        await self.say(user, place)


def next_weekday(day: date, weekday: int) -> date:
    return day + timedelta(days=(weekday - day.weekday()) % 7)
