"""Poll answers, admin /presenze corrections and daily jobs."""

from html import escape

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import CallbackQueryHandler, CommandHandler, PollAnswerHandler, filters

from ultimate_bot.config import MATERIALIZE_AT, POLL_CLOSE_AT, POLL_OPEN_AT, POLL_PING_AT
from ultimate_bot.core.admin import require_private_admin, require_private_staff
from ultimate_bot.core.keyboards import callback_ints, grid
from ultimate_bot.core.timeutil import WEEKDAYS_IT, fmt_date, fmt_time_range, today
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.db.models import FieldAttendance, Player
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.carpool import jobs as carpool
from ultimate_bot.features.equipment import handlers as equipment_handlers
from ultimate_bot.features.equipment import service as equipment
from ultimate_bot.features.field_attendance import jobs, service
from ultimate_bot.features.roster import service as roster
from ultimate_bot.features.schedule import service as schedule


async def on_poll_answer(update: Update, context: Ctx) -> None:
    answer = update.poll_answer
    if answer is None or answer.user is None:  # votes cast "as a chat" carry no user
        return
    async with app_ctx(context).db.begin() as db:
        training = await service.session_by_poll(db, answer.poll_id)
        if training is None:
            return
        player = await roster.get_or_create(
            db,
            answer.user.id,
            answer.user.first_name,
            answer.user.last_name,
            today(),
            username=answer.user.username,
        )
        accepted = await service.record_poll_answer(db, training, player.id, answer.option_ids)
    # A retracted vote (no options) keeps the player in their car.
    if accepted and answer.option_ids and answer.option_ids[0] != service.PRESENT_OPTION:
        await carpool.on_absent(app_ctx(context), context.bot, training.id, player.id)


def _session_label(s: Session) -> str:
    return f"{s.date:%d/%m} {fmt_time_range(s.start_time, s.end_time)} {s.location_name}"[:60]


async def corrections_start(update: Update, context: Ctx) -> None:
    if not await require_private_admin(update, context):
        return
    async with app_ctx(context).db() as db:
        sessions = await schedule.recent(db, today())
    assert update.effective_message is not None
    if not sessions:
        await update.effective_message.reply_text("Nessun allenamento negli ultimi 30 giorni.")
        return
    buttons = [
        InlineKeyboardButton(_session_label(s), callback_data=f"fs:{s.id}") for s in sessions
    ]
    await update.effective_message.reply_text(
        "Quale allenamento vuoi correggere?", reply_markup=grid(buttons, cols=1)
    )


async def _attendance_keyboard(context: Ctx, session_id: int) -> InlineKeyboardMarkup:
    async with app_ctx(context).db() as db:
        players = await roster.list_players(db)
        present = await service.present_ids(db, session_id)
    return grid(
        [
            InlineKeyboardButton(
                f"{'✅' if p.id in present else '❌'} {p.full_name}",
                callback_data=f"fa:{session_id}:{p.id}",
            )
            for p in players
        ]
    )


async def session_chosen(update: Update, context: Ctx) -> None:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return
    (session_id,) = callback_ints(query.data)
    async with app_ctx(context).db() as db:
        training = await db.get(Session, session_id)
    await query.answer()
    if training is None:
        await query.edit_message_text("Allenamento non trovato.")
        return
    await query.edit_message_text(
        f"<b>{escape(_session_label(training))}</b>\nTocca un giocatore per cambiare presenza.",
        reply_markup=await _attendance_keyboard(context, session_id),
    )


async def toggle(update: Update, context: Ctx) -> None:
    query = update.callback_query
    assert query is not None and update.effective_user is not None
    if not await require_private_admin(update, context):
        return
    session_id, player_id = callback_ints(query.data)
    ctx = app_ctx(context)
    async with ctx.db.begin() as db:
        answered = await db.get(FieldAttendance, (session_id, player_id)) is not None
        present = await service.toggle_admin(db, session_id, player_id, update.effective_user.id)
        training = await db.get(Session, session_id)
        extra = None
        if present and not answered and training is not None and training.poll_closed:
            extra = await equipment.add_extra(db, training, player_id)
    await query.answer("Presente ✅" if present else "Assente ❌")
    await query.edit_message_reply_markup(await _attendance_keyboard(context, session_id))
    if extra is not None and training is not None:
        await equipment_handlers.announce_extra(ctx, context.bot, training, extra)
    if not present:
        await carpool.on_absent(ctx, context.bot, session_id, player_id)


def _names(label: str, players: list[Player]) -> str:
    names = ", ".join(escape(p.full_name) for p in players) or "—"
    return f"{label} ({len(players)}): {names}"


async def poll_status(update: Update, context: Ctx) -> None:
    if not await require_private_staff(update, context):
        return
    ctx = app_ctx(context)
    async with ctx.db() as db:
        polls = await service.open_polls(db)
        results = {s.id: await service.poll_results(db, s.id) for s in polls}
    assert update.effective_message is not None
    if not polls:
        await update.effective_message.reply_text("Nessun sondaggio aperto.")
        return
    blocks = []
    for s in polls:
        present, absent, missing = results[s.id]
        day = f"{WEEKDAYS_IT[s.date.weekday()]} {fmt_date(s.date)}"
        lines = [f"📊 <b>Sondaggio {day}</b>", *await jobs.info_lines(ctx, s), ""]
        lines += [
            _names("✅ Presenti", present),
            _names("❌ Assenti", absent),
            _names("⏳ Non votanti", missing),
        ]
        blocks.append("\n".join(lines))
    await update.effective_message.reply_text("\n\n".join(blocks), disable_web_page_preview=True)


async def _on_startup_catch_up(context: Ctx) -> None:
    await jobs.catch_up(app_ctx(context), context.bot)


def register(app: App) -> None:
    app.add_handler(PollAnswerHandler(on_poll_answer))
    app.add_handler(CommandHandler("presenze", corrections_start, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("sondaggio", poll_status))
    app.add_handler(CallbackQueryHandler(session_chosen, pattern=r"^fs:\d+$"))
    app.add_handler(CallbackQueryHandler(toggle, pattern=r"^fa:\d+:\d+$"))

    jq = app.job_queue
    assert jq is not None
    jq.run_daily(jobs.materialize_job, MATERIALIZE_AT, name="materialize")
    jq.run_daily(jobs.open_job, POLL_OPEN_AT, name="poll_open")
    jq.run_daily(jobs.ping_job, POLL_PING_AT, name="poll_ping")
    jq.run_daily(jobs.close_job, POLL_CLOSE_AT, name="poll_close")
    jq.run_once(_on_startup_catch_up, when=5, name="poll_catch_up")
