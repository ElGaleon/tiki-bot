"""/classifica, /stats and the monthly summary job."""

from html import escape

from telegram import Update
from telegram.constants import ChatType
from telegram.ext import CommandHandler

from ultimate_bot.config import MONTHLY_SUMMARY_AT
from ultimate_bot.core.mention import mention_player
from ultimate_bot.core.timeutil import MONTHS_IT, month_bounds, parse_date, previous_month, today
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.features.roster import service as roster
from ultimate_bot.features.stats import service
from ultimate_bot.features.topics import service as topics

STATS_USAGE = "Uso: /stats GG/MM/AAAA GG/MM/AAAA (es. /stats 01/09/2026 30/11/2026)"


async def leaderboard(update: Update, context: Ctx) -> None:
    start, _ = month_bounds(today())
    async with app_ctx(context).db() as db:
        stats = await service.compute(db, start, today(), today())
    assert update.effective_message is not None
    title = f"Classifica di {MONTHS_IT[start.month - 1]}"
    await update.effective_message.reply_text(service.format_report(stats, start, today(), title))


async def stats_range(update: Update, context: Ctx) -> None:
    assert update.effective_message is not None
    args = context.args or []
    dates = [parse_date(a) for a in args] if len(args) == 2 else []
    if len(dates) != 2 or dates[0] is None or dates[1] is None or dates[0] > dates[1]:
        await update.effective_message.reply_text(STATS_USAGE)
        return
    start, end = dates[0], dates[1]
    async with app_ctx(context).db() as db:
        stats = await service.compute(db, start, end, today())
    await update.effective_message.reply_text(
        service.format_report(stats, start, end, "Statistiche presenze")
    )


def monthly_summary_text(stats: list[service.PlayerStats], month_name: str, report: str) -> str:
    lines = [report, "", f"🏆 <b>Premiazione di {month_name}</b>"]
    for label, field in (("Campo", True), ("Palestra", False)):
        best = service.winners(stats, field)
        if best:
            count = best[0].field_present if field else best[0].gym_count
            names = ", ".join(mention_player(s.player) for s in best)
            lines.append(f"{label}: {names} ({count})")
        else:
            lines.append(f"{label}: nessun vincitore")
    return "\n".join(lines)


async def monthly_job(context: Ctx) -> None:
    ctx = app_ctx(context)
    start, end = previous_month(today())
    async with ctx.db() as db:
        target = await topics.get_topic(db, topics.GENERALE)
        stats = await service.compute(db, start, end, today())
    if target is None:
        return
    month_name = MONTHS_IT[start.month - 1]
    report = service.format_report(stats, start, end, f"Riepilogo di {month_name}")
    await context.bot.send_message(
        ctx.group_id,
        monthly_summary_text(stats, month_name, report),
        message_thread_id=target.thread_id,
    )


def site_link(base_url: str | None, token: str | None) -> str | None:
    if not base_url or not token:
        return None
    return f"{base_url.rstrip('/')}/s/{token}/"


async def site(update: Update, context: Ctx) -> None:
    message, user, chat = update.effective_message, update.effective_user, update.effective_chat
    assert message is not None and user is not None and chat is not None
    if chat.type != ChatType.PRIVATE:
        await message.reply_text("Il link del sito te lo mando in privato: scrivimi /sito.")
        return
    async with app_ctx(context).db() as db:
        player = await roster.by_telegram_id(db, user.id)
    if player is None or not player.registered:
        await message.reply_text("Prima registrati con /registrami, poi riprova /sito.")
        return
    settings = app_ctx(context).settings
    token = settings.stats_token.get_secret_value() if settings.stats_token else None
    link = site_link(settings.stats_base_url, token)
    if link is None:
        await message.reply_text("Il sito statistiche non è disponibile.")
        return
    await message.reply_text(
        f'📊 <a href="{escape(link)}">Sito statistiche della squadra</a>\n'
        "Il link è riservato alla squadra: non condividerlo fuori."
    )


def register(app: App) -> None:
    app.add_handler(CommandHandler("classifica", leaderboard))
    app.add_handler(CommandHandler("sito", site))
    app.add_handler(CommandHandler("stats", stats_range))
    assert app.job_queue is not None
    app.job_queue.run_monthly(monthly_job, MONTHLY_SUMMARY_AT, day=1, name="monthly_summary")
