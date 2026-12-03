"""Carpool message lifecycle: publish, refresh, close at start, catch-up, cross-feature hooks."""

import logging
from collections.abc import Sequence
from datetime import datetime
from html import escape
from typing import cast

from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest, TelegramError
from telegram.ext import JobQueue

from ultimate_bot.core.mention import mention_player
from ultimate_bot.core.timeutil import fmt_time, fmt_time_range, now, today
from ultimate_bot.core.types import AppContext, Ctx, app_ctx
from ultimate_bot.db.models import SESSION_CANCELLED, Player
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.carpool import service
from ultimate_bot.features.topics import service as topics

log = logging.getLogger(__name__)

OFFER_PAYLOAD = "cp_"
REQUEST_PAYLOAD = "cpr_"
BUTTON_NAME_MAX = 20


def job_queue(context: Ctx) -> JobQueue[Ctx]:
    jq = context.job_queue
    assert jq is not None
    return cast(JobQueue[Ctx], jq)  # PTB types it with an unbound generic


def offer_link(bot_username: str, session_id: int, payload: str = OFFER_PAYLOAD) -> str:
    return f"https://t.me/{bot_username}?start={payload}{session_id}"


def render(
    board: service.Board, at: datetime, bot_username: str
) -> tuple[str, InlineKeyboardMarkup | None]:
    """Message text and keyboard, rebuilt from the DB on every change."""
    t = board.training
    lines = [
        f"🚗 <b>Passaggi</b> · allenamento {t.date:%d/%m} ore "
        f"{fmt_time_range(t.start_time, t.end_time)}",
        f"📍 {escape(t.location_name)}",
        "",
    ]
    if t.status == SESSION_CANCELLED:
        return "\n".join([*lines, "❌ <b>Allenamento annullato.</b>"]), None
    if not board.cars:
        lines.append("Nessuna auto per ora.")
    for car in board.cars:
        o = car.offer
        lines.append(
            f"<b>{escape(car.driver.full_name)}</b> · 🕗 {fmt_time(o.departure_time)} "
            f"da {escape(o.departure_place)} · {car.free}/{o.seats} liberi · "
            + ("🚿 doccia dopo" if o.shower_after else "niente doccia")
        )
        if car.passengers:
            lines.append("   👥 " + ", ".join(escape(p.full_name) for p in car.passengers))
    if board.requests:
        lines += ["", "🙏 <b>Cercano passaggio</b>"]
        lines += [f"{escape(p.full_name)} da {escape(place)}" for p, place in board.requests]
    if not service.is_open(t, at):
        return "\n".join([*lines, "", "🔒 Passaggi chiusi."]), None
    rows = [
        [
            InlineKeyboardButton(
                f"🙋 {car.driver.first_name[:BUTTON_NAME_MAX]} ({car.free} liberi)",
                callback_data=f"cp:j:{car.offer.id}",
            )
        ]
        for car in board.cars
    ]
    rows += [
        [
            InlineKeyboardButton("🚗 Offro passaggio", url=offer_link(bot_username, t.id)),
            InlineKeyboardButton(
                "🙏 Cerco passaggio", url=offer_link(bot_username, t.id, REQUEST_PAYLOAD)
            ),
        ],
        [InlineKeyboardButton("❌ Ritiro offerta o richiesta", callback_data=f"cp:w:{t.id}")],
    ]
    return "\n".join(lines), InlineKeyboardMarkup(rows)


def _close_job_name(session_id: int) -> str:
    return f"carpool-close-{session_id}"


async def _close_job(context: Ctx) -> None:
    assert context.job is not None and isinstance(context.job.data, int)
    await refresh(app_ctx(context), context.bot, context.job.data)


def schedule_close(jq: JobQueue[Ctx], training: Session) -> None:
    """(Re)schedule removal of the keyboard at the training start time."""
    name = _close_job_name(training.id)
    for job in jq.get_jobs_by_name(name):
        job.schedule_removal()
    jq.run_once(_close_job, when=service.starts_at(training), data=training.id, name=name)


async def publish(ctx: AppContext, bot: Bot, jq: JobQueue[Ctx], session_id: int) -> bool:
    async with ctx.db() as db:
        training = await db.get(Session, session_id)
        target = await topics.get_topic(db, topics.PASSAGGI)
        if training is None or training.carpool_message_id is not None or target is None:
            return False
        board = await service.board(db, training)
    text, keyboard = render(board, now(), bot.username)
    message = await bot.send_message(
        ctx.group_id, text, message_thread_id=target.thread_id, reply_markup=keyboard
    )
    async with ctx.db.begin() as db:
        training = await db.get(Session, session_id)
        assert training is not None
        training.carpool_message_id = message.message_id
    schedule_close(jq, training)
    return True


async def refresh(ctx: AppContext, bot: Bot, session_id: int) -> None:
    """Re-render the carpool message from the DB. No-op if it was never published."""
    async with ctx.db() as db:
        training = await db.get(Session, session_id)
        if training is None or training.carpool_message_id is None:
            return
        board = await service.board(db, training)
    text, keyboard = render(board, now(), bot.username)
    try:
        await bot.edit_message_text(
            text, ctx.group_id, training.carpool_message_id, reply_markup=keyboard
        )
    except BadRequest as err:
        if "not modified" not in str(err).lower():
            log.warning("Cannot edit carpool message for session %s: %s", session_id, err)


async def notify_withdrawn(
    ctx: AppContext, bot: Bot, training: Session, driver: Player, passengers: Sequence[Player]
) -> None:
    if not passengers:
        return
    async with ctx.db() as db:
        target = await topics.get_topic(db, topics.PASSAGGI)
    if target is None:
        return
    names = ", ".join(mention_player(p) for p in passengers)
    await bot.send_message(
        ctx.group_id,
        f"⚠️ {escape(driver.full_name)} ha ritirato il passaggio per l'allenamento delle "
        f"{fmt_time(training.start_time)}: {names}, cercate un'altra auto.",
        message_thread_id=target.thread_id,
        reply_to_message_id=training.carpool_message_id,
    )


# --- hooks called by other features after their own commit ---------------------------


async def on_absent(ctx: AppContext, bot: Bot, session_id: int, player_id: int) -> None:
    """Attendance became absent: leave the car, or withdraw the offer if driving."""
    async with ctx.db.begin() as db:
        training = await db.get(Session, session_id)
        driver = await db.get(Player, player_id)
        if training is None or driver is None or not service.is_open(training, now()):
            return
        passengers = await service.release_absent(db, session_id, player_id)
    await refresh(ctx, bot, session_id)
    if passengers:
        await notify_withdrawn(ctx, bot, training, driver, passengers)


async def on_cancelled(ctx: AppContext, bot: Bot, session_id: int) -> None:
    async with ctx.db.begin() as db:
        await service.clear_session(db, session_id)
    await refresh(ctx, bot, session_id)


async def on_created_or_edited(
    ctx: AppContext, bot: Bot, jq: JobQueue[Ctx], session_id: int
) -> None:
    """New same-day extra gets its message now; an edited one is re-rendered and re-timed."""
    async with ctx.db() as db:
        training = await db.get(Session, session_id)
    if training is None:
        return
    if training.carpool_message_id is not None:
        await refresh(ctx, bot, session_id)
        schedule_close(jq, training)
    elif service.should_publish_now(training, now()):
        await publish(ctx, bot, jq, session_id)


# --- scheduled jobs ----------------------------------------------------------------------


async def publish_today(ctx: AppContext, bot: Bot, jq: JobQueue[Ctx]) -> None:
    current = now()
    async with ctx.db() as db:
        pending = [
            s.id
            for s in await service.needing_message(db, today())
            if service.should_publish_now(s, current)
        ]
    for session_id in pending:
        try:
            await publish(ctx, bot, jq, session_id)
        except TelegramError:
            log.exception("Cannot publish carpool message for session %s", session_id)


async def open_job(context: Ctx) -> None:
    await publish_today(app_ctx(context), context.bot, job_queue(context))


async def catch_up_job(context: Ctx) -> None:
    """At startup: re-arm close jobs, close started ones, publish what is missing."""
    ctx, jq = app_ctx(context), job_queue(context)
    current = now()
    async with ctx.db() as db:
        published = await service.published_on(db, today())
    for s in published:
        if service.is_open(s, current):
            schedule_close(jq, s)
        else:
            await refresh(ctx, context.bot, s.id)
    await publish_today(ctx, context.bot, jq)
