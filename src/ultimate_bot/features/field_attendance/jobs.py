"""Poll publishing (16:00 the day before), 13:00 ping, 15:00 close and restart catch-up."""

import logging
from datetime import date, datetime, timedelta

from telegram import Bot
from telegram.error import BadRequest, TelegramError

from ultimate_bot.config import MISSED_VOTES_LIMIT, POLL_CLOSE_AT, POLL_OPEN_AT, TZ
from ultimate_bot.core.mention import mention_player
from ultimate_bot.core.timeutil import fmt_time, fmt_time_range, now, today
from ultimate_bot.core.training_text import training_lines
from ultimate_bot.core.types import AppContext, Ctx, app_ctx
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.equipment import service as equipment
from ultimate_bot.features.field_attendance import service
from ultimate_bot.features.pastry import service as pastry
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.topics import service as topics
from ultimate_bot.features.weather.service import forecast_text

log = logging.getLogger(__name__)

QUESTION_MAX = 300


def poll_window_open(day: date, at: datetime) -> bool:
    """The poll of a training on `day` runs from 16:00 the day before to 15:00 that day."""
    opens = datetime.combine(day - timedelta(days=1), POLL_OPEN_AT, tzinfo=TZ)
    return opens <= at < datetime.combine(day, POLL_CLOSE_AT, tzinfo=TZ)


def poll_days(at: datetime) -> list[date]:
    """Training days whose poll window contains `at`: today before 15:00, tomorrow from 16:00."""
    days = (at.date(), at.date() + timedelta(days=1))
    return [d for d in days if poll_window_open(d, at)]


def poll_question(s: Session) -> str:
    when = fmt_time_range(s.start_time, s.end_time)
    return f"Allenamento {s.date:%d/%m} ore {when} – {s.location_name}"[:QUESTION_MAX]


async def info_lines(ctx: AppContext, training: Session) -> list[str]:
    """Time, place and weather lines of a session, in the shared training layout."""
    weather = await forecast_text(
        ctx.http, training.date, training.start_time, training.lat, training.lon
    )
    return training_lines(
        training.start_time,
        training.end_time,
        training.location_name,
        training.lat,
        training.lon,
        weather,
    )


async def publish_poll(ctx: AppContext, bot: Bot, session_id: int) -> bool:
    """Send info message + native poll for one session and persist the poll id."""
    async with ctx.db() as db:
        training = await db.get(Session, session_id)
        target = await topics.get_topic(db, topics.CAMPO)
        pastries = await pastry.open_entries(db)
    if training is None or training.poll_id is not None or target is None:
        return False

    tomorrow = training.date > today()
    title = "Allenamento di domani" if tomorrow else "Allenamento di oggi"
    lines = [f"🥏 <b>{title}</b>", *await info_lines(ctx, training)]
    if pastries:
        lines += [
            "",
            "🧁 <b>Paste da portare:</b>",
            pastry.format_list(pastries, with_mentions=True),
        ]
    lines += [
        "",
        f"Vota entro {'domani alle' if tomorrow else 'le'} {fmt_time(POLL_CLOSE_AT)}. "
        "Fanno fede le presenze del bot (/classifica).",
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
    try:  # pinned in its topic until close_poll; a missing permission must not break the poll
        await bot.pin_chat_message(ctx.group_id, poll_message.message_id, disable_notification=True)
    except TelegramError:
        log.warning("Cannot pin poll of session %s", session_id, exc_info=True)
    return True


def missed_votes_text(missed: list[service.MissedVote]) -> str:
    names = ", ".join(
        f"{mention_player(m.player)} ({MISSED_VOTES_LIMIT if m.penalized else m.strikes}"
        f"/{MISSED_VOTES_LIMIT})"
        for m in missed
    )
    lines = [f"⏰ Nessun voto entro le {fmt_time(POLL_CLOSE_AT)}: {names}"]
    penalized = [mention_player(m.player) for m in missed if m.penalized]
    if penalized:
        lines.append(f"🧁 Tre mancate risposte, passano alla lista paste: {', '.join(penalized)}")
    return "\n".join(lines)


async def close_poll(ctx: AppContext, bot: Bot, session_id: int) -> None:
    # Duty is chosen in the closing transaction, so a restart never picks twice.
    async with ctx.db.begin() as db:
        training = await db.get(Session, session_id)
        if training is None or training.poll_closed:
            return
        training.poll_closed = True
        message_id = training.poll_message_id
        duty = [mention_player(p) for p in await equipment.assign(db, training)]
        missed = await service.apply_missed_votes(db, training, today())
        target = await topics.get_topic(db, topics.CAMPO) if duty or missed else None
    if message_id is not None:
        try:
            await bot.stop_poll(ctx.group_id, message_id)
        except BadRequest as err:  # already closed or message deleted
            log.info("stop_poll for session %s: %s", session_id, err)
        try:
            await bot.unpin_chat_message(ctx.group_id, message_id)
        except TelegramError as err:  # never pinned, already unpinned or message deleted
            log.info("unpin poll for session %s: %s", session_id, err)
    if target is not None:
        try:
            await bot.send_message(
                ctx.group_id,
                equipment.duty_text(training, duty),
                message_thread_id=target.thread_id,
                reply_to_message_id=message_id,
                allow_sending_without_reply=True,
            )
        except TelegramError:
            log.exception("Cannot send equipment duty for session %s", session_id)
    if target is not None and missed:
        try:
            await bot.send_message(
                ctx.group_id,
                missed_votes_text(missed),
                message_thread_id=target.thread_id,
                reply_to_message_id=message_id,
                allow_sending_without_reply=True,
            )
        except TelegramError:
            log.exception("Cannot send missed votes for session %s", session_id)


async def open_due_polls(ctx: AppContext, bot: Bot) -> None:
    """Plan the coming days and publish every missing poll whose window is open now."""
    async with ctx.db.begin() as db:
        await schedule.materialize(db, today())
        pending = [s.id for d in poll_days(now()) for s in await service.needing_poll(db, d)]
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
    await open_due_polls(app_ctx(context), context.bot)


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
    await open_due_polls(ctx, bot)
