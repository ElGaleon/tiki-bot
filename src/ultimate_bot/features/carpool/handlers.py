"""Carpool buttons in the passaggi topic and the private offer conversation."""

from typing import Any

from telegram import InlineKeyboardButton, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)

from ultimate_bot.config import CARPOOL_OPEN_AT, CONVERSATION_TIMEOUT_SECONDS
from ultimate_bot.core.keyboards import callback_ints, grid
from ultimate_bot.core.timeutil import fmt_time, now
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.db.models import CarpoolOffer, Player
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.carpool import jobs, service
from ultimate_bot.features.carpool.service import RideResult
from ultimate_bot.features.roster import service as roster

SEATS, SHOWER, PLACE, TIME, REQUEST_PLACE = range(30, 35)
NOT_REGISTERED = "Prima registrati: scrivimi in privato /registrami."
CLOSED = "Passaggi chiusi."
NOTHING_TO_WITHDRAW = "Non hai offerte né richieste da ritirare"

RIDE_REPLIES: dict[RideResult, tuple[str, bool]] = {
    RideResult.JOINED: ("Sei a bordo 🚗", False),
    RideResult.LEFT: ("Sei sceso dall'auto.", False),
    RideResult.FULL: ("Auto piena", True),
    RideResult.OTHER_CAR: ("Sei già in un'altra auto", True),
    RideResult.OWN_CAR: ("Guidi tu: non puoi salire in un'altra auto.", True),
    RideResult.GONE: ("Questa offerta non c'è più.", True),
}


async def _registered_player(update: Update, context: Ctx) -> Player | None:
    user = update.effective_user
    if user is None:
        return None
    async with app_ctx(context).db() as db:
        player = await roster.by_telegram_id(db, user.id)
    return player if player is not None and player.registered else None


def button_id(data: str | None) -> int:
    """Trailing id of 'cp:j:<id>' / 'cp:w:<id>' (two-part prefix, so not callback_ints)."""
    return int((data or "").rsplit(":", 1)[-1])


def _data(context: Ctx) -> dict[Any, Any]:
    assert context.user_data is not None
    return context.user_data


# --- buttons in the group --------------------------------------------------------------


async def join_pressed(update: Update, context: Ctx) -> None:
    query = update.callback_query
    assert query is not None
    offer_id = button_id(query.data)
    player = await _registered_player(update, context)
    if player is None:
        await query.answer(NOT_REGISTERED, show_alert=True)
        return
    ctx = app_ctx(context)
    async with ctx.db.begin() as db:
        offer = await db.get(CarpoolOffer, offer_id)
        training = await db.get(Session, offer.session_id) if offer is not None else None
        if training is not None and not service.is_open(training, now()):
            result = None
        else:
            result = await service.toggle_ride(db, offer_id, player.id)
    if result is None:
        await query.answer(CLOSED, show_alert=True)
        return
    text, alert = RIDE_REPLIES[result]
    await query.answer(text, show_alert=alert)
    if training is not None and result in (RideResult.JOINED, RideResult.LEFT):
        await jobs.refresh(ctx, context.bot, training.id)


async def withdraw_pressed(update: Update, context: Ctx) -> None:
    query = update.callback_query
    assert query is not None
    session_id = button_id(query.data)
    player = await _registered_player(update, context)
    if player is None:
        await query.answer(NOTHING_TO_WITHDRAW, show_alert=True)
        return
    ctx = app_ctx(context)
    async with ctx.db.begin() as db:
        training = await db.get(Session, session_id)
        if training is None or not service.is_open(training, now()):
            await query.answer(CLOSED, show_alert=True)
            return
        passengers = await service.withdraw(db, session_id, player.id)
        request_removed = passengers is None and await service.withdraw_request(
            db, session_id, player.id
        )
    if request_removed:
        await query.answer("Richiesta ritirata.")
        await jobs.refresh(ctx, context.bot, session_id)
        return
    if passengers is None:
        await query.answer(NOTHING_TO_WITHDRAW, show_alert=True)
        return
    await query.answer("Offerta ritirata.")
    await jobs.refresh(ctx, context.bot, session_id)
    await jobs.notify_withdrawn(ctx, context.bot, training, player, passengers)


# --- private offer conversation (/start cp_<session_id>) -----------------------------


async def _open_training(context: Ctx, session_id: int) -> Session | None:
    async with app_ctx(context).db() as db:
        training = await db.get(Session, session_id)
    return training if training is not None and service.is_open(training, now()) else None


async def offer_start(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and context.args
    session_id = int(context.args[0].removeprefix(jobs.OFFER_PAYLOAD))
    if await _registered_player(update, context) is None:
        await message.reply_text(NOT_REGISTERED)
        return ConversationHandler.END
    training = await _open_training(context, session_id)
    if training is None:
        await message.reply_text(CLOSED)
        return ConversationHandler.END
    _data(context)["carpool"] = {"session_id": session_id}
    buttons = [
        InlineKeyboardButton(str(n), callback_data=f"cpo:{session_id}:{n}")
        for n in range(service.MIN_SEATS, service.MAX_SEATS + 1)
    ]
    await message.reply_text(
        f"🚗 Passaggio per l'allenamento del {training.date:%d/%m} "
        f"ore {fmt_time(training.start_time)}.\nQuanti <b>posti liberi</b> hai?",
        reply_markup=grid(buttons, cols=4),
    )
    return SEATS


async def seats_chosen(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None
    session_id, seats = callback_ints(query.data)
    draft = _data(context).get("carpool")
    await query.answer()
    if draft is None or draft["session_id"] != session_id:
        await query.edit_message_text("Offerta scaduta: riparti dal pulsante nel gruppo.")
        return ConversationHandler.END
    draft["seats"] = service.validate_seats(seats)
    await query.edit_message_text(
        f"Posti: {seats}. Dopo l'allenamento fai la <b>doccia</b>? Serve a chi torna con te.",
        reply_markup=grid(
            [
                InlineKeyboardButton("🚿 Sì, doccia", callback_data=f"cps:{session_id}:1"),
                InlineKeyboardButton("No, niente doccia", callback_data=f"cps:{session_id}:0"),
            ],
            cols=2,
        ),
    )
    return SHOWER


async def shower_chosen(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None
    session_id, shower = callback_ints(query.data)
    draft = _data(context).get("carpool")
    await query.answer()
    if draft is None or draft["session_id"] != session_id:
        await query.edit_message_text("Offerta scaduta: riparti dal pulsante nel gruppo.")
        return ConversationHandler.END
    draft["shower"] = shower == 1
    await query.edit_message_text(
        ("🚿 Doccia dopo." if draft["shower"] else "Niente doccia.")
        + " Da dove parti? Scrivi il <b>punto di partenza</b>."
    )
    return PLACE


async def place_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None
    try:
        _data(context)["carpool"]["place"] = service.validate_place(message.text)
    except service.CarpoolError as err:
        await message.reply_text(f"{err} Riprova.")
        return PLACE
    await message.reply_text("A che <b>ora</b> parti? Formato HH:MM, per esempio 18:15.")
    return TIME


async def time_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None
    draft = _data(context).pop("carpool")
    training = await _open_training(context, draft["session_id"])
    player = await _registered_player(update, context)
    if training is None or player is None:
        await message.reply_text(CLOSED if player is not None else NOT_REGISTERED)
        return ConversationHandler.END
    try:
        departure = service.parse_departure_time(message.text, training.start_time)
    except service.CarpoolError as err:
        _data(context)["carpool"] = draft
        await message.reply_text(f"{err}")
        return TIME
    ctx = app_ctx(context)
    try:
        async with ctx.db.begin() as db:
            await service.upsert_offer(
                db,
                training.id,
                player.id,
                draft["seats"],
                draft["place"],
                departure,
                shower=draft["shower"],
            )
    except service.CarpoolError as err:
        await message.reply_text(f"{err} Riparti dal pulsante nel gruppo.")
        return ConversationHandler.END
    await message.reply_text("✅ Offerta salvata. La trovi nel topic Passaggi.")
    await jobs.refresh(ctx, context.bot, training.id)
    return ConversationHandler.END


# --- private ride request conversation (/start cpr_<session_id>) --------------------


async def request_start(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and context.args
    session_id = int(context.args[0].removeprefix(jobs.REQUEST_PAYLOAD))
    if await _registered_player(update, context) is None:
        await message.reply_text(NOT_REGISTERED)
        return ConversationHandler.END
    training = await _open_training(context, session_id)
    if training is None:
        await message.reply_text(CLOSED)
        return ConversationHandler.END
    _data(context)["carpool_request"] = session_id
    await message.reply_text(
        f"🙏 Cerchi un passaggio per l'allenamento del {training.date:%d/%m} "
        f"ore {fmt_time(training.start_time)}.\nDa dove parti? Scrivi il <b>punto di partenza</b>."
    )
    return REQUEST_PLACE


async def request_place_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None
    session_id = _data(context).get("carpool_request")
    training = await _open_training(context, session_id) if session_id is not None else None
    player = await _registered_player(update, context)
    if training is None or player is None:
        _data(context).pop("carpool_request", None)
        await message.reply_text(CLOSED if player is not None else NOT_REGISTERED)
        return ConversationHandler.END
    try:
        place = service.validate_place(message.text)
    except service.CarpoolError as err:
        await message.reply_text(f"{err} Riprova.")
        return REQUEST_PLACE
    _data(context).pop("carpool_request", None)
    ctx = app_ctx(context)
    try:
        async with ctx.db.begin() as db:
            await service.upsert_request(db, training.id, player.id, place)
    except service.CarpoolError as err:
        await message.reply_text(str(err))
        return ConversationHandler.END
    await message.reply_text("✅ Richiesta salvata. La trovi nel topic Passaggi.")
    await jobs.refresh(ctx, context.bot, training.id)
    return ConversationHandler.END


async def cancel(update: Update, context: Ctx) -> int:
    _data(context).pop("carpool", None)
    _data(context).pop("carpool_request", None)
    if update.effective_message is not None:
        await update.effective_message.reply_text("Annullato.")
    return ConversationHandler.END


def register(app: App) -> None:
    private = filters.ChatType.PRIVATE
    text = filters.TEXT & ~filters.COMMAND & private
    # Must be added before roster's conversation: both enter on /start in the same group.
    app.add_handler(
        ConversationHandler(
            entry_points=[
                CommandHandler(
                    "start",
                    offer_start,
                    filters=private & filters.Regex(rf"^/start {jobs.OFFER_PAYLOAD}\d+$"),
                ),
                CommandHandler(
                    "start",
                    request_start,
                    filters=private & filters.Regex(rf"^/start {jobs.REQUEST_PAYLOAD}\d+$"),
                ),
            ],
            states={
                SEATS: [CallbackQueryHandler(seats_chosen, pattern=r"^cpo:\d+:\d+$")],
                SHOWER: [CallbackQueryHandler(shower_chosen, pattern=r"^cps:\d+:[01]$")],
                PLACE: [MessageHandler(text, place_given)],
                TIME: [MessageHandler(text, time_given)],
                REQUEST_PLACE: [MessageHandler(text, request_place_given)],
            },
            fallbacks=[CommandHandler("annulla", cancel)],
            name="carpool_offer",
            allow_reentry=True,
            conversation_timeout=CONVERSATION_TIMEOUT_SECONDS,
        )
    )
    app.add_handler(CallbackQueryHandler(join_pressed, pattern=r"^cp:j:\d+$"))
    app.add_handler(CallbackQueryHandler(withdraw_pressed, pattern=r"^cp:w:\d+$"))

    jq = app.job_queue
    assert jq is not None
    jq.run_daily(jobs.open_job, CARPOOL_OPEN_AT, name="carpool_open")
    # After field_attendance's catch-up (when=5), which materializes today's sessions.
    jq.run_once(jobs.catch_up_job, when=10, name="carpool_catch_up")
