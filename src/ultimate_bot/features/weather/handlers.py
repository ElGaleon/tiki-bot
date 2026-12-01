"""/meteo: forecast for the trainings of a day, at their start hour."""

from datetime import date, datetime
from html import escape

from telegram import Update
from telegram.ext import CommandHandler

from ultimate_bot.config import TZ
from ultimate_bot.core.timeutil import WEEKDAYS_IT, fmt_date, fmt_time_range, today
from ultimate_bot.core.types import App, AppContext, Ctx, app_ctx
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.weather.service import fetch_forecast

USAGE = (
    "Risponderò solo se mi chiami in questi modi:\n"
    "/meteo (oggi)\n"
    "/meteo oggi\n"
    "/meteo domani\n"
    "/meteo dd/mm/yy\n"
    "/meteo dd/mm/yyyy"
)
NO_COORDS = "previsione non disponibile: luogo senza posizione"
UNAVAILABLE = "previsione non disponibile"


async def weather_text(ctx: AppContext, day: date, planned: list[schedule.Planned]) -> str:
    title = f"{WEEKDAYS_IT[day.weekday()]} {fmt_date(day)}"
    if not planned:
        return f"🥏 Nessun allenamento {title}."
    lines = [f"🌦️ <b>Meteo allenamento {title}</b>"]
    for p in planned:
        lines.append(
            f"🕗 {fmt_time_range(p.start_time, p.end_time)} · 📍 {escape(p.location_name)}"
        )
        if p.cancelled:
            lines.append("❌ annullato")
        elif p.lat is None or p.lon is None:
            lines.append(NO_COORDS)
        else:
            when = datetime.combine(day, p.start_time, tzinfo=TZ)
            forecast = await fetch_forecast(ctx.http, p.lat, p.lon, when)
            lines.append(forecast.describe() if forecast is not None else UNAVAILABLE)
    return "\n".join(lines)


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
    await message.reply_text(await weather_text(ctx, day, planned))


def register(app: App) -> None:
    app.add_handler(CommandHandler("meteo", weather_command))
