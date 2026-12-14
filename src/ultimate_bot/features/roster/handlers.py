"""/start, /registrami (private conversation), group join requests, admin /giocatori and
/registrazioni."""

import logging
from html import escape

from telegram import Bot, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest, TelegramError
from telegram.ext import (
    CallbackQueryHandler,
    ChatJoinRequestHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)

from ultimate_bot.config import CONVERSATION_TIMEOUT_SECONDS
from ultimate_bot.core.admin import require_private_admin
from ultimate_bot.core.keyboards import callback_ints, player_picker
from ultimate_bot.core.mention import mention_player
from ultimate_bot.core.timeutil import fmt_date, today
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.db.models import Player
from ultimate_bot.features.roster import service

log = logging.getLogger(__name__)

FIRST, LAST, BIRTH, STAFF = range(4)
EDIT_PICK, EDIT_VALUE = range(10, 12)
REGISTER_PAYLOAD = "registrami"

HELP = (
    "🥏 Ciao! Sono il bot della squadra.\n\n"
    "/registrami – registra nome, cognome e data di nascita\n"
    "/allenamento oggi|domani|GG/MM/AAAA – c'è allenamento?\n"
    "/classifica – presenze del mese\n"
    "/stats GG/MM/AAAA GG/MM/AAAA – presenze in un periodo\n"
    "/mie_stats – le tue presenze della stagione\n"
    "/sito – link al sito statistiche\n"
    "/paste – chi deve portare le paste\n\n"
    "Staff, coach e capitani: /sondaggio\n"
    "Coach e capitani: /stagione /ricorrenti /allenamento_extra /modifica_allenamento "
    "/annulla_allenamento /presenze /responsabili /responsabile_extra /palestra_correggi "
    "/giocatori /registrazioni "
    "/paste_aggiungi /paste_fatto"
)


async def start(update: Update, context: Ctx) -> int:
    if context.args and context.args[0] == REGISTER_PAYLOAD:
        return await register_start(update, context)
    if update.effective_message is not None:
        await update.effective_message.reply_text(HELP)
    return ConversationHandler.END


async def register_start(update: Update, context: Ctx) -> int:
    if update.effective_message is not None:
        await update.effective_message.reply_text("Come ti chiami? Scrivi il tuo <b>nome</b>.")
    return FIRST


def _register_button(bot: Bot) -> InlineKeyboardMarkup:
    link = f"https://t.me/{bot.username}?start={REGISTER_PAYLOAD}"
    return InlineKeyboardMarkup([[InlineKeyboardButton("Registrati", url=link)]])


async def register_in_group(update: Update, context: Ctx) -> None:
    if update.effective_message is None:
        return
    await update.effective_message.reply_text(
        "La registrazione si fa in privato 👇", reply_markup=_register_button(context.bot)
    )


async def _approve(context: Ctx, user_id: int) -> bool:
    """Approve the user's pending join request. False when there is none."""
    try:
        return await context.bot.approve_chat_join_request(app_ctx(context).group_id, user_id)
    except BadRequest as err:  # no pending request, or already a member
        log.info("No join request to approve for %s: %s", user_id, err)
    except TelegramError:  # e.g. missing invite permission: never break registration
        log.warning("Cannot approve join request of %s", user_id, exc_info=True)
    return False


async def on_join_request(update: Update, context: Ctx) -> None:
    request = update.chat_join_request
    if request is None:
        return
    async with app_ctx(context).db() as session:
        player = await service.by_telegram_id(session, request.from_user.id)
    if player is not None and player.registered:
        await _approve(context, request.from_user.id)
        return
    try:
        await context.bot.send_message(
            request.user_chat_id,
            "🥏 Ciao! Per entrare nel gruppo della squadra registrati con nome, cognome e "
            "data di nascita. Appena finisci ti faccio entrare.",
            reply_markup=_register_button(context.bot),
        )
    except TelegramError:
        log.warning("Cannot message join requester %s", request.from_user.id, exc_info=True)


async def got_first(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None and context.user_data is not None
    try:
        context.user_data["first"] = service.validate_name(message.text)
    except service.ValidationError as err:
        await message.reply_text(f"{err} Riprova con il nome.")
        return FIRST
    await message.reply_text("Ora il <b>cognome</b>.")
    return LAST


async def got_last(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None and context.user_data is not None
    try:
        context.user_data["last"] = service.validate_name(message.text)
    except service.ValidationError as err:
        await message.reply_text(f"{err} Riprova con il cognome.")
        return LAST
    await message.reply_text("Data di nascita? Formato <b>GG/MM/AAAA</b>.")
    return BIRTH


STAFF_QUESTION = "Fai parte dello <b>staff</b> (coach, preparatore…)?"
STAFF_KEYBOARD = InlineKeyboardMarkup(
    [
        [
            InlineKeyboardButton("Sì", callback_data="rs:1"),
            InlineKeyboardButton("No", callback_data="rs:0"),
        ]
    ]
)


async def got_birth(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None and context.user_data is not None
    try:
        context.user_data["birth"] = service.validate_birthdate(message.text, today())
    except service.ValidationError as err:
        await message.reply_text(f"{err} Riprova.")
        return BIRTH
    await message.reply_text(STAFF_QUESTION, reply_markup=STAFF_KEYBOARD)
    return STAFF


async def staff_text(update: Update, context: Ctx) -> int:
    assert update.effective_message is not None
    await update.effective_message.reply_text(
        f"Usa i pulsanti. {STAFF_QUESTION}", reply_markup=STAFF_KEYBOARD
    )
    return STAFF


async def staff_chosen(update: Update, context: Ctx) -> int:
    query = update.callback_query
    user = update.effective_user
    assert query is not None and user is not None and context.user_data is not None
    (staff,) = callback_ints(query.data)
    birthdate = context.user_data.pop("birth")
    async with app_ctx(context).db.begin() as session:
        player = await service.register(
            session,
            user.id,
            context.user_data.pop("first"),
            context.user_data.pop("last"),
            birthdate,
            today(),
            staff=bool(staff),
            username=user.username,
        )
    await query.answer()
    role = "staff" if player.staff else "giocatore"
    text = (
        f"✅ Registrato: <b>{escape(player.full_name)}</b> ({role}), nato il {fmt_date(birthdate)}."
    )
    if await _approve(context, user.id):
        text += "\nRichiesta di accesso al gruppo approvata: benvenuto in squadra!"
    await query.edit_message_text(text)
    return ConversationHandler.END


async def cancel(update: Update, context: Ctx) -> int:
    if context.user_data is not None:
        context.user_data.clear()
    if update.effective_message is not None:
        await update.effective_message.reply_text("Operazione annullata.")
    return ConversationHandler.END


# --- admin: /registrazioni --------------------------------------------------


def registration_report(players: list[Player]) -> str:
    done = [p for p in players if p.registered]
    missing = [p for p in players if not p.registered]
    lines = [f"✅ <b>Registrati ({len(done)})</b>", *(escape(p.full_name) for p in done)]
    lines += ["", f"❌ <b>Non registrati ({len(missing)})</b>", *map(mention_player, missing)]
    lines += ["", "<i>Elenco solo chi il bot conosce: chi non ha mai votato o postato non c'è.</i>"]
    return "\n".join(lines)


async def registrations(update: Update, context: Ctx) -> None:
    if not await require_private_admin(update, context):
        return
    async with app_ctx(context).db() as session:
        players = await service.list_players(session)
    assert update.effective_message is not None
    await update.effective_message.reply_text(registration_report(players))


# --- admin: /giocatori -------------------------------------------------------

FIELD_LABELS = {"first": "Nome", "last": "Cognome", "birth": "Data di nascita (GG/MM/AAAA)"}


async def players_list(update: Update, context: Ctx) -> int:
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    async with app_ctx(context).db() as session:
        players = await service.list_players(session)
    assert update.effective_message is not None
    if not players:
        await update.effective_message.reply_text("Nessun giocatore ancora.")
        return ConversationHandler.END
    await update.effective_message.reply_text(
        "Scegli il giocatore da modificare:", reply_markup=player_picker(players, "rp")
    )
    return EDIT_PICK


async def player_chosen(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    (player_id,) = callback_ints(query.data)
    async with app_ctx(context).db() as session:
        player = await session.get(Player, player_id)
    await query.answer()
    if player is None:
        await query.edit_message_text("Giocatore non trovato.")
        return ConversationHandler.END
    await _show_player(query, player)
    return EDIT_PICK


async def _show_player(query: CallbackQuery, player: Player) -> None:
    birth = fmt_date(player.birthdate) if player.birthdate else "—"
    buttons = [
        [InlineKeyboardButton(label.split(" (")[0], callback_data=f"rf:{player.id}:{key}")]
        for key, label in FIELD_LABELS.items()
    ]
    staff = "sì" if player.staff else "no"
    buttons.append([InlineKeyboardButton(f"Staff: {staff} 🔁", callback_data=f"rt:{player.id}")])
    await query.edit_message_text(
        f"<b>{escape(player.full_name)}</b>\nNascita: {birth}\n"
        f"Registrato: {'sì' if player.registered else 'no'}\nStaff: {staff}\n\n"
        "Cosa vuoi modificare?",
        reply_markup=InlineKeyboardMarkup(buttons),
    )


async def staff_toggled(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    (player_id,) = callback_ints(query.data)
    async with app_ctx(context).db.begin() as session:
        player = await session.get(Player, player_id)
        if player is not None:
            player.staff = not player.staff
    await query.answer()
    if player is None:
        await query.edit_message_text("Giocatore non trovato.")
        return ConversationHandler.END
    await _show_player(query, player)
    return EDIT_PICK


async def field_chosen(update: Update, context: Ctx) -> int:
    query = update.callback_query
    assert query is not None and query.data is not None and context.user_data is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    _, player_id, field = query.data.split(":")
    context.user_data["edit"] = (int(player_id), field)
    await query.answer()
    await query.edit_message_text(f"Scrivi il nuovo valore per: <b>{FIELD_LABELS[field]}</b>")
    return EDIT_VALUE


async def value_given(update: Update, context: Ctx) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None and context.user_data is not None
    if not await require_private_admin(update, context):
        return ConversationHandler.END
    player_id, field = context.user_data["edit"]
    try:
        async with app_ctx(context).db.begin() as session:
            player = await service.update_field(session, player_id, field, message.text, today())
    except service.ValidationError as err:
        await message.reply_text(f"{err} Riprova.")
        return EDIT_VALUE
    context.user_data.pop("edit", None)
    await message.reply_text(f"✅ Aggiornato {escape(player.full_name)}.")
    return ConversationHandler.END


def register(app: App) -> None:
    private = filters.ChatType.PRIVATE
    text = filters.TEXT & ~filters.COMMAND & private
    app.add_handler(
        ConversationHandler(
            entry_points=[
                CommandHandler("start", start, filters=private),
                CommandHandler("registrami", register_start, filters=private),
            ],
            states={
                FIRST: [MessageHandler(text, got_first)],
                LAST: [MessageHandler(text, got_last)],
                BIRTH: [MessageHandler(text, got_birth)],
                STAFF: [
                    CallbackQueryHandler(staff_chosen, pattern=r"^rs:[01]$"),
                    MessageHandler(text, staff_text),
                ],
            },
            fallbacks=[CommandHandler("annulla", cancel)],
            name="registration",
            allow_reentry=True,
            conversation_timeout=CONVERSATION_TIMEOUT_SECONDS,
        )
    )
    app.add_handler(
        CommandHandler("registrami", register_in_group, filters=filters.ChatType.GROUPS)
    )
    app.add_handler(ChatJoinRequestHandler(on_join_request))
    app.add_handler(CommandHandler("registrazioni", registrations, filters=private))
    app.add_handler(
        ConversationHandler(
            entry_points=[CommandHandler("giocatori", players_list, filters=private)],
            states={
                EDIT_PICK: [
                    CallbackQueryHandler(player_chosen, pattern=r"^rp:\d+$"),
                    CallbackQueryHandler(field_chosen, pattern=r"^rf:\d+:(first|last|birth)$"),
                    CallbackQueryHandler(staff_toggled, pattern=r"^rt:\d+$"),
                ],
                EDIT_VALUE: [MessageHandler(text, value_given)],
            },
            fallbacks=[CommandHandler("annulla", cancel)],
            name="player_edit",
            allow_reentry=True,
            conversation_timeout=CONVERSATION_TIMEOUT_SECONDS,
        )
    )
