"""/scheda for everyone, /scheda_aggiungi for admins."""

from html import escape

from telegram import Update
from telegram.ext import CommandHandler, ConversationHandler, MessageHandler, filters

from ultimate_bot.config import CONVERSATION_TIMEOUT_SECONDS
from ultimate_bot.core.admin import require_private_admin
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.features.gym_plan import service

FILE = 40


async def show(update: Update, context: Ctx) -> None:
    async with app_ctx(context).db() as db:
        plan = await service.latest(db)
    message = update.effective_message
    assert message is not None
    if plan is None:
        await message.reply_text("🏋️ Non c'è ancora una scheda palestra.")
        return
    await message.reply_document(plan.file_id, caption="🏋️ Scheda palestra")


async def add_start(update: Update, context: Ctx) -> int:
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    assert update.effective_message is not None
    await update.effective_message.reply_text(
        "Inviami la nuova scheda palestra come file PDF o XLSX, oppure /annulla."
    )
    return FILE


async def file_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and update.effective_user is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    document = message.document
    if document is None or not service.is_allowed(document.file_name, document.mime_type):
        await message.reply_text("Formato non valido: invia un file PDF o XLSX, oppure /annulla.")
        return FILE
    name = document.file_name or "scheda"
    async with app_ctx(context).db.begin() as db:
        await service.add(db, document.file_id, name, update.effective_user.id)
    await message.reply_text(f"🏋️ Scheda aggiornata: <b>{escape(name)}</b>")
    return ConversationHandler.END


async def abort(update: Update, context: Ctx) -> int:
    if update.effective_message is not None:
        await update.effective_message.reply_text("Operazione annullata.")
    return ConversationHandler.END


def register(app: App) -> None:
    private = filters.ChatType.PRIVATE
    app.add_handler(CommandHandler("scheda", show))
    app.add_handler(
        ConversationHandler(
            entry_points=[CommandHandler("scheda_aggiungi", add_start, filters=private)],
            states={
                FILE: [
                    MessageHandler(
                        (filters.Document.ALL | filters.PHOTO | filters.TEXT)
                        & ~filters.COMMAND
                        & private,
                        file_given,
                    )
                ],
            },
            fallbacks=[CommandHandler("annulla", abort)],
            name="gym_plan_add",
            allow_reentry=True,
            conversation_timeout=CONVERSATION_TIMEOUT_SECONDS,
        )
    )
