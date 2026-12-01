"""Gym photos in the gym topic and admin /palestra_correggi."""

import logging
from datetime import date, timedelta
from html import escape

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ReactionEmoji
from telegram.error import TelegramError
from telegram.ext import CallbackQueryHandler, CommandHandler, MessageHandler, filters

from ultimate_bot.core.admin import require_private_admin
from ultimate_bot.core.keyboards import callback_ints, grid, player_picker
from ultimate_bot.core.timeutil import to_rome, today
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.db.models import Player
from ultimate_bot.features.gym import service
from ultimate_bot.features.roster import service as roster
from ultimate_bot.features.topics import service as topics

log = logging.getLogger(__name__)

CORRECTION_DAYS = 28


async def on_photo(update: Update, context: Ctx) -> None:
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None or user.is_bot or message.sender_chat is not None:
        return
    ctx = app_ctx(context)
    thread_id = message.message_thread_id if message.is_topic_message else None
    async with ctx.db.begin() as db:
        target = await topics.get_topic(db, topics.PALESTRA)
        if target is None or target.thread_id != thread_id:
            return
        player = await roster.get_or_create(db, user.id, user.first_name, user.last_name, today())
        counted = await service.checkin(db, player.id, to_rome(message.date).date(), message.id)
    if counted:
        try:
            await message.set_reaction(ReactionEmoji.FIRE)
        except TelegramError:
            log.warning("Cannot react to gym photo", exc_info=True)


async def corrections_start(update: Update, context: Ctx) -> None:
    if not await require_private_admin(update, context):
        return
    async with app_ctx(context).db() as db:
        players = await roster.list_players(db)
    assert update.effective_message is not None
    if not players:
        await update.effective_message.reply_text("Nessun giocatore ancora.")
        return
    await update.effective_message.reply_text(
        "Di chi vuoi correggere la palestra?", reply_markup=player_picker(players, "gp")
    )


async def _days_keyboard(context: Ctx, player_id: int) -> InlineKeyboardMarkup:
    end = today()
    start = end - timedelta(days=CORRECTION_DAYS - 1)
    async with app_ctx(context).db() as db:
        done = set((await service.checkin_dates(db, start, end, player_id)).get(player_id, []))
    days = [start + timedelta(days=i) for i in range(CORRECTION_DAYS)]
    return grid(
        [
            InlineKeyboardButton(
                f"{'✅' if d in done else '·'} {d:%d/%m}",
                callback_data=f"gt:{player_id}:{d:%Y%m%d}",
            )
            for d in days
        ],
        cols=4,
    )


async def player_chosen(update: Update, context: Ctx) -> None:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return
    (player_id,) = callback_ints(query.data)
    async with app_ctx(context).db() as db:
        player = await db.get(Player, player_id)
    await query.answer()
    if player is None:
        await query.edit_message_text("Giocatore non trovato.")
        return
    await query.edit_message_text(
        f"Palestra di <b>{escape(player.full_name)}</b> (ultimi {CORRECTION_DAYS} giorni).\n"
        "Tocca un giorno per aggiungere o togliere la presenza.",
        reply_markup=await _days_keyboard(context, player_id),
    )


async def toggle_day(update: Update, context: Ctx) -> None:
    query = update.callback_query
    assert query is not None and query.data is not None
    if not await require_private_admin(update, context):
        return
    _, player_s, day_s = query.data.split(":")
    day = date(int(day_s[:4]), int(day_s[4:6]), int(day_s[6:]))
    async with app_ctx(context).db.begin() as db:
        counted = await service.toggle_admin(db, int(player_s), day)
    await query.answer(f"{day:%d/%m}: {'aggiunta' if counted else 'rimossa'}")
    await query.edit_message_reply_markup(await _days_keyboard(context, int(player_s)))


def register(app: App) -> None:
    app.add_handler(
        MessageHandler(filters.PHOTO & filters.ChatType.SUPERGROUP & ~filters.FORWARDED, on_photo)
    )
    app.add_handler(
        CommandHandler("palestra_correggi", corrections_start, filters=filters.ChatType.PRIVATE)
    )
    app.add_handler(CallbackQueryHandler(player_chosen, pattern=r"^gp:\d+$"))
    app.add_handler(CallbackQueryHandler(toggle_day, pattern=r"^gt:\d+:\d{8}$"))
