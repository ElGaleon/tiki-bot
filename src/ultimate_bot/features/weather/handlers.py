"""/meteo: forecast for the trainings of a day, at their start hour."""

from telegram import Update
from telegram.ext import CommandHandler

from ultimate_bot.core.timeutil import today
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.schedule.handlers import trainings_text

USAGE = (
    "Risponderò solo se mi chiami in questi modi:\n"
    "/meteo (oggi)\n"
    "/meteo oggi\n"
    "/meteo domani\n"
    "/meteo dd/mm/yy\n"
    "/meteo dd/mm/yyyy"
)


async def weather_command(update: Update, context: Ctx) -> None:
    message = update.effective_message
    if message is None:
        return
    args = context.args or []
    day = today() if not args else None
    if len(args) == 1:
        day = schedule.parse_lookup_day(args[0], today())
    if day is None:
        await message.reply_text(USAGE)
        return
    ctx = app_ctx(context)
    async with ctx.db() as db:
        planned = await schedule.trainings_on(db, day, today())
    text = await trainings_text(ctx, day, planned, "🌦️ <b>Meteo allenamento")
    await message.reply_text(text, disable_web_page_preview=True)


def register(app: App) -> None:
    app.add_handler(CommandHandler("meteo", weather_command))
