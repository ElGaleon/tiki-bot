"""Poll publishing, 13:00 ping, 15:00 close and restart catch-up."""

import logging
from datetime import datetime

from telegram import Bot
from telegram.error import BadRequest, TelegramError

from ultimate_bot.config import POLL_CLOSE_AT, POLL_OPEN_AT, TZ
from ultimate_bot.core.mention import mention_player
from ultimate_bot.core.places import place_link
from ultimate_bot.core.timeutil import fmt_time, fmt_time_range, now, today
from ultimate_bot.core.types import AppContext, Ctx, app_ctx
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.equipment import service as equipment
from ultimate_bot.features.field_attendance import service
from ultimate_bot.features.pastry import service as pastry
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.topics import service as topics
from ultimate_bot.features.weather.service import fetch_forecast

log = logging.getLogger(__name__)

QUESTION_MAX = 300


def poll_window_open(at: datetime) -> bool:
    return POLL_OPEN_AT <= at.time() < POLL_CLOSE_AT


def poll_question(s: Session) -> str:
    when = fmt_time_range(s.start_time, s.end_time)
    return f"Allenamento {s.date:%d/%m} ore {when} – {s.location_name}"[:QUESTION_MAX]


async def forecast_line(ctx: AppContext, training: Session) -> str | None:
    """Weather for the session's place and start hour, None without coords or on failure."""
    if training.lat is None or training.lon is None:
        return None
    when = datetime.combine(training.date, training.start_time, tzinfo=TZ)
    forecast = await fetch_forecast(ctx.http, training.lat, training.lon, when)
    return forecast.describe() if forecast is not None else None


async def publish_poll(ctx: AppContext, bot: Bot, session_id: int) -> bool:
    """Send info message + native poll for one session and persist the poll id."""
    async with ctx.db() as db:
        training = await db.get(Session, session_id)
        target = await topics.get_topic(db, topics.CAMPO)
        pastries = await pastry.open_entries(db)
    if training is None or training.poll_id is not None or target is None:
        return False

    lines = [
        "🥏 <b>Allenamento di oggi</b>",
        f"🕗 {fmt_time_range(training.start_time, training.end_time)}",
        f"📍 {place_link(training.location_name, training.lat, training.lon)}",
    ]
    if weather := await forecast_line(ctx, training):
        lines.append(weather)
    if pastries:
        lines += [
            "",
            "🧁 <b>Paste da portare:</b>",
            pastry.format_list(pastries, with_mentions=True),
        ]
    lines += [
        "",
        f"Vota entro le {fmt_time(POLL_CLOSE_AT)}. Fanno fede le presenze del bot (/classifica).",
    ]

    await bot.send_message(
        ctx.group_id,
        "\n".join(lines),
        message_thread_id=target.thread_id,
        disable_web_page_preview=True,  # keep the Maps link compact
    )
    poll_message = await bot.send_poll(
        ctx.group_id,
        poll_question(training),
        list(service.OPTIONS),
        is_anonymous=False,
        allows_multiple_answers=False,
        message_thread_id=target.thread_id,
    )
    assert poll_message.poll is not None
    async with ctx.db.begin() as db:
        training = await db.get(Session, session_id)
        assert training is not None
        training.poll_id = poll_message.poll.id
        training.poll_message_id = poll_message.message_id
    return True


async def close_poll(ctx: AppContext, bot: Bot, session_id: int) -> None:
    # Duty is chosen in the closing transaction, so a restart never picks twice.
    async with ctx.db.begin() as db:
        training = await db.get(Session, session_id)
        if training is None or training.poll_closed:
            return
        training.poll_closed = True
        message_id = training.poll_message_id
        duty = [mention_player(p) for p in await equipment.assign(db, training)]
        target = await topics.get_topic(db, topics.CAMPO) if duty else None
    if message_id is not None:
        try:
            await bot.stop_poll(ctx.group_id, message_id)
        except BadRequest as err:  # already closed or message deleted
            log.info("stop_poll for session %s: %s", session_id, err)
    if target is not None:
        try:
            await bot.send_message(
                ctx.group_id,
                "🎒 <b>Responsabili materiale</b> per l'allenamento delle "
                f"{fmt_time(training.start_time)}: {', '.join(duty)}",
                message_thread_id=target.thread_id,
                reply_to_message_id=message_id,
                allow_sending_without_reply=True,
            )
        except TelegramError:
            log.exception("Cannot send equipment duty for session %s", session_id)


async def open_todays_polls(ctx: AppContext, bot: Bot) -> None:
    async with ctx.db.begin() as db:
        await schedule.materialize(db, today())
        pending = [s.id for s in await service.needing_poll(db, today())]
    for session_id in pending:
        try:
            await publish_poll(ctx, bot, session_id)
        except TelegramError:
            log.exception("Cannot publish poll for session %s", session_id)


async def close_due_polls(ctx: AppContext, bot: Bot) -> None:
    """Close polls from past days, and today's once 15:00 has passed."""
    current = now()
    async with ctx.db() as db:
        polls = await service.open_polls(db, up_to=current.date())
    for s in polls:
        if s.date < current.date() or current.time() >= POLL_CLOSE_AT:
            await close_poll(ctx, bot, s.id)


async def open_job(context: Ctx) -> None:
    await open_todays_polls(app_ctx(context), context.bot)


async def close_job(context: Ctx) -> None:
    await close_due_polls(app_ctx(context), context.bot)


async def materialize_job(context: Ctx) -> None:
    async with app_ctx(context).db.begin() as db:
        await schedule.materialize(db, today())


async def ping_job(context: Ctx) -> None:
    ctx = app_ctx(context)
    async with ctx.db() as db:
        target = await topics.get_topic(db, topics.CAMPO)
        polls = [s for s in await service.open_polls(db) if s.date == today()]
        missing = {s.id: await service.non_voters(db, s.id) for s in polls}
    if target is None:
        return
    for s in polls:
        players = missing[s.id]
        if not players:
            continue
        names = ", ".join(mention_player(p) for p in players)
        await context.bot.send_message(
            ctx.group_id,
            f"⏰ Manca il vostro voto per l'allenamento delle {fmt_time(s.start_time)}: {names}\n"
            f"Il sondaggio chiude alle {fmt_time(POLL_CLOSE_AT)}.",
            message_thread_id=target.thread_id,
            reply_to_message_id=s.poll_message_id,
        )


async def catch_up(ctx: AppContext, bot: Bot) -> None:
    """Run at startup: recover from downtime during the poll window."""
    await close_due_polls(ctx, bot)
    if poll_window_open(now()):
        await open_todays_polls(ctx, bot)
    else:
        async with ctx.db.begin() as db:
            await schedule.materialize(db, today())
