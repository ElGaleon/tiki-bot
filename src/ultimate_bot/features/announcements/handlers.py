"""/annuncio: the bot owner posts an announcement in the general topic."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)

from ultimate_bot.config import CONVERSATION_TIMEOUT_SECONDS
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.features.topics import service as topics

TEXT, CONFIRM = range(2)
DRAFT = "announcement"


def _is_owner(update: Update, context: Ctx) -> bool:
    owner = app_ctx(context).settings.owner_user_id
    user = update.effective_user
    return owner is not None and user is not None and user.id == owner


async def start(update: Update, context: Ctx) -> int:
    assert update.effective_message is not None
    if not _is_owner(update, context):
        await update.effective_message.reply_text("Comando riservato al creatore del bot.")
        return ConversationHandler.END
    await update.effective_message.reply_text(
        "📣 Scrivi il testo dell'annuncio (puoi usare grassetto, corsivo e link), oppure /annulla."
    )
    return TEXT


async def text_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and context.user_data is not None
    if not _is_owner(update, context):
        return ConversationHandler.END
    # text_html is rebuilt by Telegram from the entities: already escaped, formatting kept.
    context.user_data[DRAFT] = message.text_html
    await message.reply_text(
        f"Anteprima:\n\n{message.text_html}",
        reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("📣 Pubblica", callback_data="an:ok"),
                    InlineKeyboardButton("Annulla", callback_data="an:no"),
                ]
            ]
        ),
    )
    return CONFIRM


async def confirmed(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None and context.user_data is not None
    if not _is_owner(update, context):
        await query.answer("Comando riservato al creatore del bot.", show_alert=True)
        return ConversationHandler.END
    await query.answer()
    draft: str | None = context.user_data.pop(DRAFT, None)
    if query.data != "an:ok" or draft is None:
        await query.edit_message_text("Annuncio annullato.")
        return ConversationHandler.END
    ctx = app_ctx(context)
    async with ctx.db() as db:
        target = await topics.get_topic(db, topics.GENERALE)
    if target is None:
        await query.edit_message_text(
            "Topic generale non impostato: usa /imposta_topic generale nel gruppo e riprova."
        )
        return ConversationHandler.END
    await context.bot.send_message(ctx.group_id, draft, message_thread_id=target.thread_id)
    await query.edit_message_text("✅ Annuncio pubblicato nel topic generale.")
    return ConversationHandler.END


async def abort(update: Update, context: Ctx) -> int:
    if context.user_data is not None:
        context.user_data.pop(DRAFT, None)
    if update.effective_message is not None:
        await update.effective_message.reply_text("Annuncio annullato.")
    return ConversationHandler.END


def register(app: App) -> None:
    private = filters.ChatType.PRIVATE
    app.add_handler(
        ConversationHandler(
            entry_points=[CommandHandler("annuncio", start, filters=private)],
            states={
                TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND & private, text_given)],
                CONFIRM: [CallbackQueryHandler(confirmed, pattern=r"^an:(ok|no)$")],
            },
            fallbacks=[CommandHandler("annulla", abort)],
            name="announcement",
            allow_reentry=True,
            conversation_timeout=CONVERSATION_TIMEOUT_SECONDS,
        )
    )
