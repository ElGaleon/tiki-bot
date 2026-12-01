"""Drop updates that do not come from the team group or a private chat."""

from telegram import Update
from telegram.constants import ChatType
from telegram.ext import ApplicationHandlerStop, TypeHandler

from ultimate_bot.core.types import App, Ctx, app_ctx


def is_allowed_chat(chat_type: str, chat_id: int, group_id: int) -> bool:
    return chat_type == ChatType.PRIVATE or chat_id == group_id


async def _guard(update: object, context: Ctx) -> None:
    if not isinstance(update, Update):
        return
    chat = update.effective_chat
    # Poll answers carry no chat; they are matched to known polls later.
    if chat is not None and not is_allowed_chat(chat.type, chat.id, app_ctx(context).group_id):
        raise ApplicationHandlerStop


def register(app: App) -> None:
    app.add_handler(TypeHandler(Update, _guard), group=-1)
