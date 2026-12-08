"""Admin gate for handlers."""

from sqlalchemy import select
from telegram import Update

from ultimate_bot.core.types import Ctx, app_ctx
from ultimate_bot.db.models import Player

REFUSAL = "⛔ Comando riservato a coach e capitani."
STAFF_REFUSAL = "⛔ Comando riservato a staff, coach e capitani."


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


async def require_private_staff(update: Update, context: Ctx) -> bool:
    """Private chat and the sender is a group admin or a staff member."""
    chat, user, message = update.effective_chat, update.effective_user, update.effective_message
    if chat is not None and chat.type != "private":
        if message is not None:
            await message.reply_text("Usa questo comando in chat privata con me.")
        return False
    if user is None:
        return False
    ctx = app_ctx(context)
    if await ctx.admins.is_admin(context.bot, user.id):
        return True
    async with ctx.db() as db:
        staff = await db.scalar(select(Player.staff).where(Player.telegram_user_id == user.id))
    if staff:
        return True
    if message is not None:
        await message.reply_text(STAFF_REFUSAL)
    return False
