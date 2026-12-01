"""Birthday detection."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.core.timeutil import is_birthday
from ultimate_bot.db.models import Player


async def birthdays_on(session: AsyncSession, day: date) -> list[Player]:
    result = await session.execute(select(Player).where(Player.birthdate.is_not(None)))
    return [
        p for p in result.scalars() if p.birthdate is not None and is_birthday(p.birthdate, day)
    ]
