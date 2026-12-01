"""/paste for everyone, /paste_aggiungi and /paste_fatto for admins."""

from html import escape
from typing import Any

from telegram import InlineKeyboardButton, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)

from ultimate_bot.config import CONVERSATION_TIMEOUT_SECONDS
from ultimate_bot.core.admin import require_private_admin
from ultimate_bot.core.keyboards import callback_ints, grid, player_picker
from ultimate_bot.core.timeutil import today
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.db.models import Player
from ultimate_bot.features.pastry import service
from ultimate_bot.features.roster import service as roster

REASON = 30


def _data(context: Ctx) -> dict[Any, Any]:
    assert context.user_data is not None
    return context.user_data


async def show_list(update: Update, context: Ctx) -> None:
    async with app_ctx(context).db() as db:
        entries = await service.open_entries(db)
    assert update.effective_message is not None
    text = (
        "🧁 <b>Paste da portare</b>\n" + service.format_list(entries, with_mentions=False)
        if entries
        else "🧁 Nessuno deve portare le paste. Per ora…"
    )
    await update.effective_message.reply_text(text)


async def add_start(update: Update, context: Ctx) -> int:
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    async with app_ctx(context).db() as db:
        players = await roster.list_players(db)
    assert update.effective_message is not None
    if not players:
        await update.effective_message.reply_text("Nessun giocatore ancora.")
        return ConversationHandler.END
    await update.effective_message.reply_text(
        "Chi deve portare le paste?", reply_markup=player_picker(players, "pa")
    )
    return REASON


async def add_player_chosen(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    (player_id,) = callback_ints(query.data)
    _data(context)["pastry_player"] = player_id
    await query.answer()
    await query.edit_message_text("Motivo? (es. <code>ritardo</code>)")
    return REASON


async def add_reason_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None and update.effective_user is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    player_id = _data(context).pop("pastry_player", None)
    if player_id is None:
        await message.reply_text("Scegli prima il giocatore, oppure /annulla.")
        return REASON
    try:
        async with app_ctx(context).db.begin() as db:
            await service.add(db, player_id, message.text, today(), update.effective_user.id)
            player = await db.get(Player, player_id)
    except ValueError as err:
        _data(context)["pastry_player"] = player_id
        await message.reply_text(f"{err}")
        return REASON
    name = escape(player.full_name) if player else "?"
    await message.reply_text(f"🧁 {name} aggiunto alla lista paste.")
    return ConversationHandler.END


async def abort(update: Update, context: Ctx) -> int:
    _data(context).pop("pastry_player", None)
    if update.effective_message is not None:
        await update.effective_message.reply_text("Operazione annullata.")
    return ConversationHandler.END


async def settle_start(update: Update, context: Ctx) -> None:
    if not await require_private_admin(update, context):
        return
    async with app_ctx(context).db() as db:
        entries = await service.open_entries(db)
    assert update.effective_message is not None
    if not entries:
        await update.effective_message.reply_text("La lista paste è vuota.")
        return
    buttons = [
        InlineKeyboardButton(f"✅ {p.full_name} ({e.reason})"[:60], callback_data=f"pd:{e.id}")
        for e, p in entries
    ]
    await update.effective_message.reply_text(
        "Chi ha portato le paste?", reply_markup=grid(buttons, cols=1)
    )


async def settle_chosen(update: Update, context: Ctx) -> None:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return
    (entry_id,) = callback_ints(query.data)
    async with app_ctx(context).db.begin() as db:
        entry = await service.settle(db, entry_id)
    await query.answer("Segnato ✅" if entry else "Già saldato")
    await query.edit_message_text("🧁 Paste segnate come portate. Grazie!")


def register(app: App) -> None:
    private = filters.ChatType.PRIVATE
    app.add_handler(CommandHandler("paste", show_list))
    app.add_handler(
        ConversationHandler(
            entry_points=[CommandHandler("paste_aggiungi", add_start, filters=private)],
            states={
                REASON: [
                    CallbackQueryHandler(add_player_chosen, pattern=r"^pa:\d+$"),
                    MessageHandler(filters.TEXT & ~filters.COMMAND & private, add_reason_given),
                ],
            },
            fallbacks=[CommandHandler("annulla", abort)],
            name="pastry_add",
            allow_reentry=True,
            conversation_timeout=CONVERSATION_TIMEOUT_SECONDS,
        )
    )
    app.add_handler(CommandHandler("paste_fatto", settle_start, filters=private))
    app.add_handler(CallbackQueryHandler(settle_chosen, pattern=r"^pd:\d+$"))
