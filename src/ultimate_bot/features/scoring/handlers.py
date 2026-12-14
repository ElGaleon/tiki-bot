"""/partita: opens the match scorer Mini App in private chat, for admins and, during a field
training, for every registered player."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.ext import CommandHandler, filters

from ultimate_bot.core.admin import REFUSAL, require_private_admin
from ultimate_bot.core.timeutil import now
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.features.matches import service


async def open_scorer(update: Update, context: Ctx) -> None:
    message, user = update.effective_message, update.effective_user
    assert message is not None
    ctx = app_ctx(context)
    if user is not None and not await ctx.admins.is_admin(context.bot, user.id):
        async with ctx.db() as db:
            allowed = await service.can_score_at_training(db, user.id, now())
        if update.effective_chat is not None and update.effective_chat.type != "private":
            await message.reply_text("Usa questo comando in chat privata con me.")
        elif not allowed:
            await message.reply_text(
                f"{REFUSAL} Durante l'allenamento è aperto a tutti i giocatori."
            )
        else:
            await _send_button(update, context)
        return
    if not await require_private_admin(update, context):
        return
    await _send_button(update, context)


async def _send_button(update: Update, context: Ctx) -> None:
    message = update.effective_message
    assert message is not None
    base = app_ctx(context).settings.webapp_base_url
    if not base:
        await message.reply_text("L'app per le statistiche di gioco non è configurata.")
        return
    button = InlineKeyboardButton(
        "🥏 Apri le statistiche partita", web_app=WebAppInfo(f"{base.rstrip('/')}/app/")
    )
    await message.reply_text(
        "Segna linea, eventi e pull punto per punto. Aprila prima della partita: "
        "poi funziona anche senza rete.",
        reply_markup=InlineKeyboardMarkup([[button]]),
    )


def register(app: App) -> None:
    app.add_handler(CommandHandler("partita", open_scorer, filters=filters.ChatType.PRIVATE))
