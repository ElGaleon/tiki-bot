"""Admin schedule management in private chat."""

import logging
from datetime import date, time
from html import escape
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)

from ultimate_bot.config import CONVERSATION_TIMEOUT_SECONDS
from ultimate_bot.core.admin import require_private_admin
from ultimate_bot.core.keyboards import callback_ints, grid
from ultimate_bot.core.timeutil import (
    WEEKDAYS_IT,
    fmt_date,
    fmt_time_range,
    now,
    parse_day,
    today,
)
from ultimate_bot.core.training_text import training_lines
from ultimate_bot.core.types import App, AppContext, Ctx, app_ctx
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.carpool import jobs as carpool
from ultimate_bot.features.field_attendance import jobs as field_jobs
from ultimate_bot.features.schedule import service
from ultimate_bot.features.topics import service as topics
from ultimate_bot.features.weather.service import forecast_text

log = logging.getLogger(__name__)

SLOT, PLACE, EDIT_TIME = range(20, 23)
ADD_REC, EDIT_REC, EXTRA, EDIT_SESSION = "add_rec", "edit_rec", "extra", "edit_session"

PLACE_PROMPT = (
    "📍 Invia la <b>posizione</b> del campo (📎 → Posizione), incolla un link di "
    "<b>Google Maps</b> oppure scrivi <code>lat,lon</code>.\n"
    "Scrivi <code>-</code> per saltare (niente meteo)."
)
LOOKUP_USAGE = (
    "Risponderò solo se mi chiami in questi modi:\n"
    "/allenamento oggi\n"
    "/allenamento domani\n"
    "/allenamento dd/mm/yy\n"
    "/allenamento dd/mm/yyyy"
)


def _label(s: Session) -> str:
    day = WEEKDAYS_IT[s.date.weekday()]
    return f"{day} {s.date:%d/%m} {fmt_time_range(s.start_time, s.end_time)} {s.location_name}"[:60]


def _data(context: Ctx) -> dict[Any, Any]:
    assert context.user_data is not None
    return context.user_data


async def _notify_campo(ctx: AppContext, context: Ctx, text: str) -> None:
    async with ctx.db() as db:
        target = await topics.get_topic(db, topics.CAMPO)
    if target is not None:
        await context.bot.send_message(ctx.group_id, text, message_thread_id=target.thread_id)


# --- /ricorrenti ---------------------------------------------------------------


async def recurring_menu(update: Update, context: Ctx) -> int:
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    async with app_ctx(context).db() as db:
        recs = await service.list_recurring(db)
    rows = [
        [
            InlineKeyboardButton(
                f"✏️ {WEEKDAYS_IT[r.weekday]} {fmt_time_range(r.start_time, r.end_time)} "
                f"{r.location_name}"[:50],
                callback_data=f"re:{r.id}",
            ),
            InlineKeyboardButton("🗑", callback_data=f"rd:{r.id}"),
        ]
        for r in recs
    ]
    rows.append([InlineKeyboardButton("➕ Aggiungi", callback_data="ra")])
    assert update.effective_message is not None
    await update.effective_message.reply_text(
        "<b>Allenamenti ricorrenti</b>" if recs else "Nessun allenamento ricorrente.",
        reply_markup=InlineKeyboardMarkup(rows),
    )
    return SLOT


async def recurring_add(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    data = _data(context)
    if query.data == "ra":
        data["mode"], data["rec_id"] = ADD_REC, None
    else:
        data["mode"], data["rec_id"] = EDIT_REC, callback_ints(query.data)[0]
    await query.answer()
    await query.edit_message_text(
        "Scrivi <b>giorno orario luogo</b>, es. <code>mar 20:00-22:00 Parco Nord</code>"
    )
    return SLOT


async def recurring_delete(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    (rec_id,) = callback_ints(query.data)
    try:
        async with app_ctx(context).db.begin() as db:
            await service.deactivate_recurring(db, rec_id, today())
    except service.ScheduleError as err:
        await query.answer(str(err), show_alert=True)
        return ConversationHandler.END
    await query.answer()
    await query.edit_message_text("🗑 Allenamento ricorrente disattivato.")
    return ConversationHandler.END


# --- /allenamento_extra ----------------------------------------------------------


async def extra_start(update: Update, context: Ctx) -> int:
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    _data(context)["mode"] = EXTRA
    assert update.effective_message is not None
    await update.effective_message.reply_text(
        "Scrivi <b>data orario luogo</b>, es. <code>28/11/2026 20:00-22:00 Parco Nord</code>"
    )
    return SLOT


async def slot_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None
    data = _data(context)
    if "mode" not in data:
        await message.reply_text("Scegli prima un'opzione dal menu, oppure /annulla.")
        return SLOT
    try:
        if data.get("mode") == EXTRA:
            data["slot"] = service.parse_dated_slot(message.text)
            if data["slot"][0] < today():
                raise service.ScheduleError("La data è nel passato.")
        else:
            data["slot"] = service.parse_slot(message.text)
    except service.ScheduleError as err:
        await message.reply_text(f"{err}")
        return SLOT
    await message.reply_text(PLACE_PROMPT)
    return PLACE


async def place_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    lat: float | None = None
    lon: float | None = None
    if message.location is not None:
        lat, lon = message.location.latitude, message.location.longitude
    elif message.text is not None and message.text.strip() != "-":
        try:
            if message.text.strip().lower().startswith("http"):
                lat, lon = await service.resolve_maps_link(app_ctx(context).http, message.text)
            else:
                lat, lon = service.parse_coords(message.text)
        except service.ScheduleError as err:
            await message.reply_text(f"{err}")
            return PLACE
    data = _data(context)
    ctx = app_ctx(context)
    mode = data.pop("mode")
    try:
        if mode == EXTRA:
            day, start, end, name = data.pop("slot")
            async with ctx.db.begin() as db:
                created = await service.add_extra(
                    db, day, start, service.Place(name, lat, lon), end=end
                )
            await message.reply_text(f"✅ Allenamento extra creato: {escape(_label(created))}")
            # Same-day extra inside the poll window gets its poll right away.
            if day == today() and field_jobs.poll_window_open(now()):
                await field_jobs.publish_poll(ctx, context.bot, created.id)
            await carpool.on_created_or_edited(
                ctx, context.bot, carpool.job_queue(context), created.id
            )
        elif mode == EDIT_SESSION:
            start, end, name = data.pop("edit")
            session_id = data.pop("session_id")
            await _save_session_edit(
                update, context, session_id, start, end, service.Place(name, lat, lon)
            )
        else:
            weekday, start, end, name = data.pop("slot")
            place = service.Place(name, lat, lon)
            async with ctx.db.begin() as db:
                if mode == ADD_REC:
                    await service.add_recurring(db, weekday, start, place, today(), end=end)
                else:
                    await service.update_recurring(
                        db, data.pop("rec_id"), weekday, start, place, today(), end=end
                    )
            await message.reply_text(
                f"✅ Ricorrenza salvata: {WEEKDAYS_IT[weekday]} "
                f"{fmt_time_range(start, end)} {escape(name)}"
            )
    except service.ScheduleError as err:
        await message.reply_text(f"{err}")
    return ConversationHandler.END


# --- /modifica_allenamento and /annulla_allenamento ----------------------------------


async def _pick_upcoming(update: Update, context: Ctx, prefix: str, title: str) -> int:
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    async with app_ctx(context).db() as db:
        sessions = await service.upcoming(db, today())
    assert update.effective_message is not None
    if not sessions:
        await update.effective_message.reply_text("Nessun allenamento in programma.")
        return ConversationHandler.END
    buttons = [InlineKeyboardButton(_label(s), callback_data=f"{prefix}:{s.id}") for s in sessions]
    await update.effective_message.reply_text(title, reply_markup=grid(buttons, cols=1))
    return EDIT_TIME


async def edit_start(update: Update, context: Ctx) -> int:
    return await _pick_upcoming(update, context, "sm", "Quale allenamento vuoi modificare?")


async def cancel_start(update: Update, context: Ctx) -> int:
    return await _pick_upcoming(update, context, "sc", "Quale allenamento vuoi annullare?")


async def edit_chosen(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    data = _data(context)
    data["mode"], data["session_id"] = EDIT_SESSION, callback_ints(query.data)[0]
    await query.answer()
    await query.edit_message_text(
        "Scrivi il nuovo <b>orario</b> e, se cambia, il <b>luogo</b>: "
        "<code>21:00-23:00</code> oppure <code>21:00-23:00 Palazzetto</code>"
    )
    return EDIT_TIME


async def edit_time_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None
    data = _data(context)
    try:
        start, end, name = service.parse_time_place(message.text)
    except service.ScheduleError as err:
        await message.reply_text(f"{err}")
        return EDIT_TIME
    if name is not None:
        data["edit"] = (start, end, name)
        await message.reply_text(PLACE_PROMPT)
        return PLACE
    session_id = data.pop("session_id")
    data.pop("mode", None)
    await _save_session_edit(update, context, session_id, start, end, None)
    return ConversationHandler.END


async def _save_session_edit(
    update: Update,
    context: Ctx,
    session_id: int,
    start: time,
    end: time,
    place: service.Place | None,
) -> None:
    ctx = app_ctx(context)
    async with ctx.db.begin() as db:
        training = await service.edit_session(db, session_id, start, place, end=end)
    assert update.effective_message is not None
    await update.effective_message.reply_text(f"✅ Modificato: {escape(_label(training))}")
    if training.poll_id is not None and not training.poll_closed:
        day = f"{WEEKDAYS_IT[training.date.weekday()]} {fmt_date(training.date)}"
        # New place or hour means a new forecast; the 07:00 one no longer applies.
        lines = await field_jobs.info_lines(ctx, training)
        await _notify_campo(
            ctx, context, "\n".join([f"⚠️ <b>Variazione allenamento {day}</b>", *lines])
        )
    await carpool.on_created_or_edited(ctx, context.bot, carpool.job_queue(context), session_id)


async def cancel_chosen(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    (session_id,) = callback_ints(query.data)
    await query.answer()
    await query.edit_message_text(
        "Confermi l'annullamento?",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("Sì, annulla", callback_data=f"sx:{session_id}")]]
        ),
    )
    return EDIT_TIME


async def cancel_confirmed(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    (session_id,) = callback_ints(query.data)
    ctx = app_ctx(context)
    try:
        async with ctx.db.begin() as db:
            training = await service.cancel_session(db, session_id)
    except service.ScheduleError as err:
        await query.answer(str(err), show_alert=True)
        return ConversationHandler.END
    if training.poll_id is not None:
        await field_jobs.close_poll(ctx, context.bot, session_id)
    await carpool.on_cancelled(ctx, context.bot, session_id)
    await query.answer()
    await query.edit_message_text(f"❌ Annullato: {escape(_label(training))}")
    await _notify_campo(
        ctx, context, f"❌ <b>Allenamento annullato</b>: {escape(_label(training))}"
    )
    return ConversationHandler.END


# --- /stagione ------------------------------------------------------------------


SEASON_USAGE = (
    "Uso: /stagione INIZIO FINE, date GG/MM/AAAA o GG/MM/AA (es. /stagione 01/09/2026 30/06/2027)."
)


async def season_command(update: Update, context: Ctx) -> None:
    message = update.effective_message
    if message is None or not await require_private_admin(update, context):
        return
    args = context.args or []
    ctx = app_ctx(context)
    if not args:
        async with ctx.db() as db:
            season = await service.get_season(db)
        if season is None:
            text = "Stagione non impostata: le ricorrenze non hanno limiti."
        else:
            text = f"📅 Stagione: {fmt_date(season.start_date)} – {fmt_date(season.end_date)}"
        await message.reply_text(f"{text}\n{SEASON_USAGE}")
        return
    if len(args) != 2:
        await message.reply_text(SEASON_USAGE)
        return
    start, end = parse_day(args[0]), parse_day(args[1])
    for value, label, arg in ((start, "inizio", args[0]), (end, "fine", args[1])):
        if value is None:
            await message.reply_text(f"Data di {label} non valida: {escape(arg)}.\n{SEASON_USAGE}")
            return
    assert start is not None and end is not None
    try:
        async with ctx.db.begin() as db:
            season = await service.set_season(db, start, end, today())
    except service.ScheduleError as err:
        await message.reply_text(f"{err}")
        return
    first, last = fmt_date(season.start_date), fmt_date(season.end_date)
    await message.reply_text(
        f"✅ Stagione impostata: {first} – {last}.\n"
        f"Le presenze si contano dal {first} al {last}. "
        "Gli allenamenti ricorrenti fuori da queste date non vengono pianificati."
    )


# --- /allenamento ------------------------------------------------------------------


async def trainings_text(
    ctx: AppContext, day: date, planned: list[service.Planned], heading: str
) -> str:
    """`heading` + one block per training in the shared layout; also used by /meteo."""
    title = f"{WEEKDAYS_IT[day.weekday()]} {fmt_date(day)}"
    if not planned:
        return f"🥏 Nessun allenamento {title}."
    blocks = [f"{heading} {title}</b>"]
    for p in planned:
        weather = (
            "" if p.cancelled else await forecast_text(ctx.http, day, p.start_time, p.lat, p.lon)
        )
        lines = training_lines(
            p.start_time, p.end_time, p.location_name, p.lat, p.lon, weather, p.cancelled
        )
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


async def lookup_command(update: Update, context: Ctx) -> None:
    message = update.effective_message
    if message is None:
        return
    args = context.args or []
    day = service.parse_lookup_day(args[0], today()) if len(args) == 1 else None
    if day is None:
        await message.reply_text(LOOKUP_USAGE)
        return
    async with app_ctx(context).db() as db:
        planned = await service.trainings_on(db, day, today())
    text = await trainings_text(app_ctx(context), day, planned, "🥏 <b>Allenamento")
    await message.reply_text(text, disable_web_page_preview=True)


async def abort(update: Update, context: Ctx) -> int:
    _data(context).clear()
    if update.effective_message is not None:
        await update.effective_message.reply_text("Operazione annullata.")
    return ConversationHandler.END


def register(app: App) -> None:
    private = filters.ChatType.PRIVATE
    text = filters.TEXT & ~filters.COMMAND & private
    app.add_handler(CommandHandler("stagione", season_command))
    app.add_handler(CommandHandler("allenamento", lookup_command))
    app.add_handler(
        ConversationHandler(
            entry_points=[
                CommandHandler("ricorrenti", recurring_menu, filters=private),
                CommandHandler("allenamento_extra", extra_start, filters=private),
                CommandHandler("modifica_allenamento", edit_start, filters=private),
                CommandHandler("annulla_allenamento", cancel_start, filters=private),
            ],
            states={
                SLOT: [
                    CallbackQueryHandler(recurring_add, pattern=r"^(ra|re:\d+)$"),
                    CallbackQueryHandler(recurring_delete, pattern=r"^rd:\d+$"),
                    MessageHandler(text, slot_given),
                ],
                PLACE: [MessageHandler((filters.LOCATION & private) | text, place_given)],
                EDIT_TIME: [
                    CallbackQueryHandler(edit_chosen, pattern=r"^sm:\d+$"),
                    CallbackQueryHandler(cancel_chosen, pattern=r"^sc:\d+$"),
                    CallbackQueryHandler(cancel_confirmed, pattern=r"^sx:\d+$"),
                    MessageHandler(text, edit_time_given),
                ],
            },
            fallbacks=[CommandHandler("annulla", abort)],
            name="schedule_admin",
            allow_reentry=True,
            conversation_timeout=CONVERSATION_TIMEOUT_SECONDS,
        )
    )
