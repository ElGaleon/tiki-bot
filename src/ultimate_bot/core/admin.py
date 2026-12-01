"""Admin gate for handlers."""

from telegram import Update

from ultimate_bot.core.types import Ctx, app_ctx

REFUSAL = "⛔ Comando riservato a coach e capitani."


async def require_admin(update: Update, context: Ctx) -> bool:
    """True if the sender is a group admin; otherwise answer with a refusal."""
    user = update.effective_user
    if user is not None and await app_ctx(context).admins.is_admin(context.bot, user.id):
        return True
    if update.callback_query is not None:
        await update.callback_query.answer(REFUSAL, show_alert=True)
    elif update.effective_message is not None:
        await update.effective_message.reply_text(REFUSAL)
    return False


async def require_private_admin(update: Update, context: Ctx) -> bool:
    chat = update.effective_chat
    if chat is not None and chat.type != "private":
        if update.effective_message is not None:
            await update.effective_message.reply_text("Usa questo comando in chat privata con me.")
        return False
    return await require_admin(update, context)
