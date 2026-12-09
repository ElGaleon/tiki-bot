"""/classifica, /stats, /mie_stats and the monthly summary job."""

from datetime import date
from html import escape

from sqlalchemy.ext.asyncio import AsyncSession
from telegram import Update
from telegram.constants import ChatType
from telegram.ext import CommandHandler

from ultimate_bot.config import MONTHLY_SUMMARY_AT
from ultimate_bot.core.mention import mention_player
from ultimate_bot.core.timeutil import MONTHS_IT, month_bounds, parse_day, previous_month, today
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.features.matches import service as matches
from ultimate_bot.features.roster import service as roster
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.stats import service
from ultimate_bot.features.topics import service as topics

STATS_USAGE = "Uso: /stats GG/MM/AAAA GG/MM/AAAA, anche GG/MM/AA (es. /stats 01/09/2026 30/11/2026)"


OUT_OF_SEASON = "📊 Periodo fuori stagione: nessuna presenza da contare."


async def _report(
    db: AsyncSession, start: date, end: date, title: str
) -> tuple[list[service.PlayerStats], str] | None:
    """Stats and report over [start, end] limited to the season; None when outside it."""
    period = schedule.counting_period(await schedule.get_season(db), start, end)
    if period is None:
        return None
    stats = await service.compute(db, *period, today())
    return stats, service.format_report(stats, *period, title)


async def leaderboard(update: Update, context: Ctx) -> None:
    start, _ = month_bounds(today())
    async with app_ctx(context).db() as db:
        report = await _report(db, start, today(), f"Classifica di {MONTHS_IT[start.month - 1]}")
    assert update.effective_message is not None
    await update.effective_message.reply_text(report[1] if report else OUT_OF_SEASON)


async def stats_range(update: Update, context: Ctx) -> None:
    assert update.effective_message is not None
    args = context.args or []
    dates = [parse_day(a) for a in args] if len(args) == 2 else []
    if len(dates) != 2 or dates[0] is None or dates[1] is None or dates[0] > dates[1]:
        await update.effective_message.reply_text(STATS_USAGE)
        return
    async with app_ctx(context).db() as db:
        report = await _report(db, dates[0], dates[1], "Statistiche presenze")
    await update.effective_message.reply_text(report[1] if report else OUT_OF_SEASON)


async def my_stats(update: Update, context: Ctx) -> None:
    message, user = update.effective_message, update.effective_user
    assert message is not None and user is not None
    async with app_ctx(context).db() as db:
        player = await roster.by_telegram_id(db, user.id)
        if player is None or not player.registered:
            await message.reply_text("Prima registrati con /registrami, poi riprova /mie_stats.")
            return
        if player.staff:
            await message.reply_text("Lo staff non è nelle statistiche delle presenze.")
            return
        start, end = schedule.season_period(await schedule.get_season(db), today())
        # Before the season starts, season_period gives start > end.
        stats = (
            await service.player_stats(db, player, start, end, today()) if start <= end else None
        )
        game = await matches.player_game_stats_of(db, player, start, end) if stats else None
    if stats is None:
        await message.reply_text(OUT_OF_SEASON)
        return
    await message.reply_text(
        f"{service.format_player_report(stats, start, end)}\n{matches.format_game_line(game)}"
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
    month_name = MONTHS_IT[start.month - 1]
    async with ctx.db() as db:
        target = await topics.get_topic(db, topics.GENERALE)
        result = await _report(db, start, end, f"Riepilogo di {month_name}")
    if target is None or result is None:  # no summary for a month outside the season
        return
    stats, report = result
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
    app.add_handler(CommandHandler("mie_stats", my_stats))
    app.add_handler(CommandHandler("sito", site))
    app.add_handler(CommandHandler("stats", stats_range))
    assert app.job_queue is not None
    app.job_queue.run_monthly(monthly_job, MONTHLY_SUMMARY_AT, day=1, name="monthly_summary")
