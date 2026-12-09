"""/partita: opens the match scorer Mini App for admins, in private chat."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.ext import CommandHandler, filters

from ultimate_bot.core.admin import require_private_admin
from ultimate_bot.core.types import App, Ctx, app_ctx


async def open_scorer(update: Update, context: Ctx) -> None:
    if not await require_private_admin(update, context):
        return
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
