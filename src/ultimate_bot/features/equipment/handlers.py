"""Equipment duty commands: /responsabili recomputes, /responsabile_extra adds a player."""

import logging

from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import TelegramError
from telegram.ext import CallbackQueryHandler, CommandHandler, filters

from ultimate_bot.core.admin import require_private_admin
from ultimate_bot.core.keyboards import callback_ints, grid
from ultimate_bot.core.mention import mention_player
from ultimate_bot.core.timeutil import fmt_date, today
from ultimate_bot.core.types import App, AppContext, Ctx, app_ctx
from ultimate_bot.db.models import Player, TrainingSession
from ultimate_bot.features.equipment import service
from ultimate_bot.features.roster import service as roster
from ultimate_bot.features.topics import service as topics

log = logging.getLogger(__name__)


async def recompute(update: Update, context: Ctx) -> None:
    if not await require_private_admin(update, context):
        return
    ctx = app_ctx(context)
    async with ctx.db.begin() as db:
        training = await service.last_held(db, today())
        players = await service.reassign(db, training) if training else []
        target = await topics.get_topic(db, topics.CAMPO) if players else None
    message = update.effective_message
    assert message is not None
    if training is None:
        await message.reply_text("Nessun allenamento tenuto negli ultimi 30 giorni.")
        return
    if not players:
        await message.reply_text(
            f"Nessun presente all'allenamento del {fmt_date(training.date)}: "
            "nessun responsabile materiale."
        )
        return
    text = service.duty_text(training, [mention_player(p) for p in players], updated=True)
    await message.reply_text(text)
    if target is None:
        return
    try:
        await context.bot.send_message(
            ctx.group_id,
            text,
            message_thread_id=target.thread_id,
            reply_to_message_id=training.poll_message_id,
            allow_sending_without_reply=True,
        )
    except TelegramError:
        log.exception("Cannot send recomputed equipment duty for session %s", training.id)


async def announce_extra(
    ctx: AppContext, bot: Bot, training: TrainingSession, player: Player
) -> None:
    """Tell the campo topic that `player` joined the duty after the poll closed."""
    async with ctx.db() as db:
        target = await topics.get_topic(db, topics.CAMPO)
    if target is None:
        return
    try:
        await bot.send_message(
            ctx.group_id,
            service.extra_text(training, mention_player(player)),
            message_thread_id=target.thread_id,
            reply_to_message_id=training.poll_message_id,
            allow_sending_without_reply=True,
        )
    except TelegramError:
        log.exception("Cannot announce extra duty for session %s", training.id)


async def _extra_keyboard(context: Ctx, session_id: int) -> InlineKeyboardMarkup | None:
    """Buttons for the players not on duty yet; None when everyone is."""
    async with app_ctx(context).db() as db:
        on_duty = {p.id for p in await service.on_duty(db, session_id)}
        players = [p for p in await roster.athletes(db) if p.registered and p.id not in on_duty]
    if not players:
        return None
    return grid(
        [
            InlineKeyboardButton(p.full_name, callback_data=f"ex:{session_id}:{p.id}")
            for p in players
        ]
    )


async def extra_start(update: Update, context: Ctx) -> None:
    if not await require_private_admin(update, context):
        return
    async with app_ctx(context).db() as db:
        training = await service.last_held(db, today())
    message = update.effective_message
    assert message is not None
    if training is None:
        await message.reply_text("Nessun allenamento tenuto negli ultimi 30 giorni.")
        return
    keyboard = await _extra_keyboard(context, training.id)
    if keyboard is None:
        await message.reply_text("Tutti i giocatori sono già responsabili.")
        return
    await message.reply_text(
        f"Chi aggiungi ai responsabili materiale del {fmt_date(training.date)}? "
        "Si somma ai responsabili già scelti.",
        reply_markup=keyboard,
    )


async def extra_chosen(update: Update, context: Ctx) -> None:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return
    session_id, player_id = callback_ints(query.data)
    ctx = app_ctx(context)
    async with ctx.db.begin() as db:
        training = await db.get(TrainingSession, session_id)
        player = await service.add_extra(db, training, player_id) if training else None
    if training is None or player is None:
        await query.answer("Già responsabile o non idoneo.", show_alert=True)
        return
    await query.answer("Aggiunto ✅")
    keyboard = await _extra_keyboard(context, session_id)
    if keyboard is None:
        await query.edit_message_text("Tutti i giocatori sono ora responsabili.")
    else:
        await query.edit_message_reply_markup(keyboard)
    await announce_extra(ctx, context.bot, training, player)


def register(app: App) -> None:
    app.add_handler(CommandHandler("responsabili", recompute, filters=filters.ChatType.PRIVATE))
    app.add_handler(
        CommandHandler("responsabile_extra", extra_start, filters=filters.ChatType.PRIVATE)
    )
    app.add_handler(CallbackQueryHandler(extra_chosen, pattern=r"^ex:\d+:\d+$"))
