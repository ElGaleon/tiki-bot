"""/imposta_topic <ruolo>: bind the current forum topic to a role."""

from telegram import Update
from telegram.ext import CommandHandler, filters

from ultimate_bot.core.admin import require_admin
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.features.topics import service


async def set_topic(update: Update, context: Ctx) -> None:
    message = update.effective_message
    if message is None or not await require_admin(update, context):
        return
    key = (context.args or [""])[0].lower()
    if key not in service.ROLES:
        await message.reply_text("Uso: /imposta_topic " + "|".join(service.ROLES))
        return
    thread_id = message.message_thread_id if message.is_topic_message else None
    async with app_ctx(context).db.begin() as session:
        await service.set_topic(session, key, thread_id)
    await message.reply_text(f"✅ Questo topic ora è il topic <b>{key}</b>.")


def register(app: App) -> None:
    app.add_handler(CommandHandler("imposta_topic", set_topic, filters=filters.ChatType.GROUPS))
