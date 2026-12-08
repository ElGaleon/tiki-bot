"""Player registry."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.core.timeutil import age_on, parse_date
from ultimate_bot.db.models import Player

NAME_MAX = 50
MIN_AGE = 5
MAX_AGE = 100


class ValidationError(ValueError):
    pass


def validate_name(text: str) -> str:
    name = " ".join(text.split())
    if not 1 <= len(name) <= NAME_MAX:
        raise ValidationError(f"Deve avere tra 1 e {NAME_MAX} caratteri.")
    return name


def validate_birthdate(text: str, today: date) -> date:
    birthdate = parse_date(text)
    if birthdate is None:
        raise ValidationError("Data non valida, usa il formato GG/MM/AAAA.")
    if not MIN_AGE <= age_on(birthdate, today) <= MAX_AGE:
        raise ValidationError(f"L'età deve essere tra {MIN_AGE} e {MAX_AGE} anni.")
    return birthdate


async def by_telegram_id(session: AsyncSession, telegram_user_id: int) -> Player | None:
    result = await session.execute(
        select(Player).where(Player.telegram_user_id == telegram_user_id)
    )
    return result.scalar_one_or_none()


async def get_or_create(
    session: AsyncSession,
    telegram_user_id: int,
    first_name: str,
    last_name: str | None,
    today: date,
) -> Player:
    """Known player, or a new unregistered one named after the Telegram account."""
    player = await by_telegram_id(session, telegram_user_id)
    if player is None:
        player = Player(
            telegram_user_id=telegram_user_id,
            first_name=first_name[:NAME_MAX],
            last_name=(last_name or "")[:NAME_MAX],
            registered=False,
            joined_on=today,
        )
        session.add(player)
        await session.flush()
    return player


async def register(
    session: AsyncSession,
    telegram_user_id: int,
    first_name: str,
    last_name: str,
    birthdate: date,
    today: date,
    staff: bool = False,
) -> Player:
    player = await get_or_create(session, telegram_user_id, first_name, last_name, today)
    player.staff = staff
    player.first_name = validate_name(first_name)
    player.last_name = validate_name(last_name)
    player.birthdate = birthdate
    player.registered = True
    return player


async def list_players(session: AsyncSession) -> list[Player]:
    result = await session.execute(select(Player).order_by(Player.first_name, Player.last_name))
    return list(result.scalars())


async def athletes(session: AsyncSession) -> list[Player]:
    """Players counted in attendance stats: everyone but the staff."""
    result = await session.execute(
        select(Player).where(Player.staff.is_(False)).order_by(Player.first_name, Player.last_name)
    )
    return list(result.scalars())


async def registered_players(session: AsyncSession) -> list[Player]:
    result = await session.execute(
        select(Player).where(Player.registered.is_(True)).order_by(Player.first_name)
    )
    return list(result.scalars())


async def update_field(
    session: AsyncSession, player_id: int, field: str, value: str, today: date
) -> Player:
    """Admin edit of one player field ('first', 'last' or 'birth'). Raises ValidationError."""
    player = await session.get(Player, player_id)
    if player is None:
        raise ValidationError("Giocatore non trovato.")
    if field == "first":
        player.first_name = validate_name(value)
    elif field == "last":
        player.last_name = validate_name(value)
    elif field == "birth":
        player.birthdate = validate_birthdate(value, today)
    else:
        raise ValidationError(f"Campo sconosciuto: {field}")
    return player
