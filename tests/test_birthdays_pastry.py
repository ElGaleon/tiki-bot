from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import make_player
from ultimate_bot.features.birthdays import service as birthdays
from ultimate_bot.features.pastry import service as pastry


async def test_birthday_selection_feb_28_non_leap(db: AsyncSession) -> None:
    leap = await make_player(db, 1, birthdate=date(2000, 2, 29))
    await make_player(db, 2, "Luca", birthdate=date(1999, 3, 1))
    await make_player(db, 3, "Anna")
    assert [p.id for p in await birthdays.birthdays_on(db, date(2027, 2, 28))] == [leap.id]


async def test_pastry_add_settle_and_list(db: AsyncSession) -> None:
    p = await make_player(db, 1)
    today = date(2026, 11, 26)
    assert await pastry.add_birthday(db, p.id, today)
    assert not await pastry.add_birthday(db, p.id, today)  # idempotent per day
    late = await pastry.add(db, p.id, "  ritardo ", today, created_by=99)
    entries = await pastry.open_entries(db)
    assert [e.reason for e, _ in entries] == ["compleanno", "ritardo"]
    assert await pastry.settle(db, late.id) is not None
    assert await pastry.settle(db, late.id) is None
    assert [e.reason for e, _ in await pastry.open_entries(db)] == ["compleanno"]
    assert pastry.format_list(await pastry.open_entries(db), with_mentions=False) == (
        "• Mario Rossi (compleanno)"
    )
