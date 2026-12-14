"""Application wiring: settings, DB, defaults, error handler, features."""

import logging
import warnings

import httpx
from telegram import Bot, BotCommand, BotCommandScopeAllGroupChats, BotCommandScopeAllPrivateChats
from telegram.constants import ChatMemberStatus, ParseMode
from telegram.error import TelegramError
from telegram.ext import Application, Defaults
from telegram.request import BaseRequest
from telegram.warnings import PTBUserWarning

from ultimate_bot.config import TZ, Settings
from ultimate_bot.core import chat_guard
from ultimate_bot.core.auth import AdminCache
from ultimate_bot.core.types import APP_KEY, App, AppContext, Ctx
from ultimate_bot.db.base import create_engine, create_sessionmaker
from ultimate_bot.features.announcements import handlers as announcements
from ultimate_bot.features.birthdays import handlers as birthdays
from ultimate_bot.features.carpool import handlers as carpool
from ultimate_bot.features.equipment import handlers as equipment
from ultimate_bot.features.field_attendance import handlers as field_attendance
from ultimate_bot.features.gym import handlers as gym
from ultimate_bot.features.gym_plan import handlers as gym_plan
from ultimate_bot.features.matches import handlers as matches
from ultimate_bot.features.pastry import handlers as pastry
from ultimate_bot.features.roster import handlers as roster
from ultimate_bot.features.schedule import handlers as schedule
from ultimate_bot.features.scoring import handlers as scoring
from ultimate_bot.features.scoring import server as scoring_server
from ultimate_bot.features.stats import handlers as stats
from ultimate_bot.features.topics import handlers as topics
from ultimate_bot.features.weather import handlers as weather

log = logging.getLogger(__name__)

# Conversations mix text and button steps per chat on purpose; per_message tracking is not wanted.
warnings.filterwarnings("ignore", message=".*per_message=False.*", category=PTBUserWarning)

# carpool before roster: its /start cp_<id> entry must be checked before roster's generic /start.
FEATURES = (
    topics,
    carpool,
    roster,
    schedule,
    field_attendance,
    equipment,
    gym,
    gym_plan,
    matches,
    scoring,
    stats,
    birthdays,
    pastry,
    weather,
    announcements,
)

# Telegram menus per chat type. Coach commands are listed for everyone in private chats
# (the menu cannot depend on admin status there); each one re-checks admin when used.
PUBLIC_COMMANDS = [
    BotCommand("allenamento", "C'è allenamento? oggi, domani o GG/MM/AAAA"),
    BotCommand("meteo", "Meteo dell'allenamento: oggi, domani o GG/MM/AAAA"),
    BotCommand("classifica", "Presenze del mese"),
    BotCommand("stats", "Presenze in un periodo: GG/MM/AA GG/MM/AA"),
    BotCommand("mie_stats", "Le tue presenze della stagione"),
    BotCommand("paste", "Chi deve portare le paste"),
    BotCommand("scheda", "Scheda palestra"),
    BotCommand("registrami", "Registra nome, cognome e data di nascita"),
]
PRIVATE_COMMANDS = [
    BotCommand("start", "Benvenuto e registrazione"),
    BotCommand("sito", "Link al sito statistiche"),
    *PUBLIC_COMMANDS,
    BotCommand("annulla", "Annulla l'operazione in corso"),
    BotCommand("sondaggio", "Staff: risultati del sondaggio aperto"),
    BotCommand("presenze", "Coach: correggi presenze al campo"),
    BotCommand("responsabili", "Coach: ricalcola i responsabili materiale"),
    BotCommand("responsabile_extra", "Coach: aggiungi un responsabile materiale"),
    BotCommand("palestra_correggi", "Coach: correggi check-in palestra"),
    BotCommand("scheda_aggiungi", "Coach: carica la scheda palestra"),
    BotCommand("importa_partite", "Coach: importa il foglio statistiche di gioco"),
    BotCommand("partita", "Segna le statistiche di una partita (tutti, durante l'allenamento)"),
    BotCommand("ricorrenti", "Coach: allenamenti ricorrenti"),
    BotCommand("allenamento_extra", "Coach: crea un allenamento extra"),
    BotCommand("modifica_allenamento", "Coach: cambia orario o luogo"),
    BotCommand("annulla_allenamento", "Coach: annulla un allenamento"),
    BotCommand("stagione", "Coach: date della stagione"),
    BotCommand("giocatori", "Coach: elenco giocatori"),
    BotCommand("registrazioni", "Coach: chi ha completato la registrazione"),
    BotCommand("paste_aggiungi", "Coach: aggiungi alla lista paste"),
    BotCommand("paste_fatto", "Coach: segna paste portate"),
]
GROUP_COMMANDS = [
    *PUBLIC_COMMANDS,
    BotCommand("imposta_topic", "Coach: campo, palestra, generale o passaggi"),
]


async def on_error(update: object, context: Ctx) -> None:
    log.error("Unhandled error while processing update %s", update, exc_info=context.error)


async def set_command_menus(bot: Bot) -> None:
    await bot.set_my_commands(PRIVATE_COMMANDS, scope=BotCommandScopeAllPrivateChats())
    await bot.set_my_commands(GROUP_COMMANDS, scope=BotCommandScopeAllGroupChats())


async def _post_init(app: App) -> None:
    ctx: AppContext = app.bot_data[APP_KEY]
    await set_command_menus(app.bot)
    me = await app.bot.get_me()
    if not me.can_read_all_group_messages:
        log.warning("Privacy mode is ON: disable it in BotFather (/setprivacy) to see gym photos")
    try:
        member = await app.bot.get_chat_member(ctx.group_id, me.id)
        if member.status != ChatMemberStatus.ADMINISTRATOR:
            log.warning("Bot is not admin of group %s: polls/roles may fail", ctx.group_id)
    except TelegramError:
        log.exception("Bot cannot access group %s: check GROUP_CHAT_ID", ctx.group_id)
    await scoring_server.start(app)


async def _post_shutdown(app: App) -> None:
    ctx: AppContext = app.bot_data[APP_KEY]
    await scoring_server.stop(app)
    await ctx.http.aclose()


def build_application(settings: Settings, request: BaseRequest | None = None) -> App:
    """`request` replaces the HTTP layer (tests only); production uses PTB's default."""
    engine = create_engine(settings.database_url)
    ctx = AppContext(
        settings=settings,
        db=create_sessionmaker(engine),
        admins=AdminCache(settings.group_chat_id),
        http=httpx.AsyncClient(),
    )
    builder = (
        Application.builder()
        .token(settings.bot_token.get_secret_value())
        .defaults(Defaults(tzinfo=TZ, parse_mode=ParseMode.HTML))
        .post_init(_post_init)
        .post_shutdown(_post_shutdown)
    )
    if request is not None:
        builder = builder.request(request)
    app: App = builder.build()
    app.bot_data[APP_KEY] = ctx
    chat_guard.register(app)
    for feature in FEATURES:
        feature.register(app)
    app.add_error_handler(on_error)
    return app
