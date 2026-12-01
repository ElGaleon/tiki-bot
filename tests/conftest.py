from collections.abc import AsyncIterator
from datetime import date

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.db.base import Base, create_engine, create_sessionmaker
from ultimate_bot.db.models import Player


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    engine = create_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with create_sessionmaker(engine)() as session:
        yield session
    await engine.dispose()


async def make_player(
    db: AsyncSession,
    tg_id: int,
    first: str = "Mario",
    last: str = "Rossi",
    *,
    registered: bool = True,
    joined_on: date = date(2026, 1, 1),
    birthdate: date | None = None,
) -> Player:
    player = Player(
        telegram_user_id=tg_id,
        first_name=first,
        last_name=last,
        registered=registered,
        joined_on=joined_on,
        birthdate=birthdate,
    )
    db.add(player)
    await db.flush()
    return player
