"""/importa_partite: admins load the stats spreadsheet (.xlsx) into the matches tables."""

import asyncio
import logging
from io import BytesIO
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from telegram import Update
from telegram.ext import CommandHandler, ConversationHandler, MessageHandler, filters

from ultimate_bot.config import CONVERSATION_TIMEOUT_SECONDS, MATCH_IMPORT_MAX_BYTES
from ultimate_bot.core.admin import require_private_admin
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.features.matches import service
from ultimate_bot.features.matches.importer import ParseResult, parse_workbook

log = logging.getLogger(__name__)

FILE = 50
ASK = "Inviami il file .xlsx esportato dal foglio delle statistiche, oppure /annulla."
INVALID = "File non valido: invia il foglio delle statistiche in formato .xlsx, oppure /annulla."


def _parse(data: bytes) -> ParseResult:
    return parse_workbook(load_workbook(BytesIO(data), read_only=True, data_only=True))


async def import_start(update: Update, context: Ctx) -> int:
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    assert update.effective_message is not None
    await update.effective_message.reply_text(ASK)
    return FILE


async def file_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    document = message.document
    if document is None or not (document.file_name or "").lower().endswith(".xlsx"):
        await message.reply_text(INVALID)
        return FILE
    if (document.file_size or 0) > MATCH_IMPORT_MAX_BYTES:
        await message.reply_text("File troppo grande: al massimo 10 MB.")
        return FILE
    data = bytes(await (await document.get_file()).download_as_bytearray())
    try:
        # openpyxl is synchronous and slow on big sheets: keep it off the event loop.
        parsed = await asyncio.to_thread(_parse, data)
    except (BadZipFile, InvalidFileException, KeyError, ValueError):
        log.warning("Unreadable stats spreadsheet %r", document.file_name, exc_info=True)
        await message.reply_text(INVALID)
        return FILE
    async with app_ctx(context).db.begin() as db:
        report = await service.replace_imported(db, parsed.matches)
    await message.reply_text(
        service.format_import_report(report, parsed.estimated, parsed.empty, parsed.warnings)
    )
    return ConversationHandler.END


async def abort(update: Update, context: Ctx) -> int:
    if update.effective_message is not None:
        await update.effective_message.reply_text("Operazione annullata.")
    return ConversationHandler.END


def register(app: App) -> None:
    private = filters.ChatType.PRIVATE
    app.add_handler(
        ConversationHandler(
            entry_points=[CommandHandler("importa_partite", import_start, filters=private)],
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
            name="matches_import",
            allow_reentry=True,
            conversation_timeout=CONVERSATION_TIMEOUT_SECONDS,
        )
    )
