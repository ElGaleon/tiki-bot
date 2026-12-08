"""/responsabili: an admin recomputes the equipment duty of the last held training."""

import logging

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import CommandHandler, filters

from ultimate_bot.core.admin import require_private_admin
from ultimate_bot.core.mention import mention_player
from ultimate_bot.core.timeutil import fmt_date, today
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.features.equipment import service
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


def register(app: App) -> None:
    app.add_handler(CommandHandler("responsabili", recompute, filters=filters.ChatType.PRIVATE))
