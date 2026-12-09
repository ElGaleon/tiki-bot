from datetime import date, time

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import make_player
from ultimate_bot.db.models import FieldAttendance, TrainingSession
from ultimate_bot.features.roster import service as roster
from ultimate_bot.features.topics import service as topics

TODAY = date(2026, 11, 26)


@pytest.mark.parametrize("bad", ["", "   ", "x" * 51])
def test_name_validation(bad: str) -> None:
    with pytest.raises(roster.ValidationError):
        roster.validate_name(bad)


def test_name_is_trimmed() -> None:
    assert roster.validate_name("  De   Rossi ") == "De Rossi"


@pytest.mark.parametrize("bad", ["31/02/1998", "1998-03-15", "15/03/2024", "15/03/1900"])
def test_birthdate_validation(bad: str) -> None:
    with pytest.raises(roster.ValidationError):
        roster.validate_birthdate(bad, TODAY)


def test_birthdate_ok() -> None:
    assert roster.validate_birthdate("15/03/1998", TODAY) == date(1998, 3, 15)


async def test_unregistered_then_register_keeps_history(db: AsyncSession) -> None:
    p = await roster.get_or_create(db, 10, "mario_tg", None, TODAY, username=None)
    assert not p.registered
    s = TrainingSession(date=TODAY, start_time=time(20, 0), location_name="X")
    db.add(s)
    await db.flush()
    db.add(FieldAttendance(session_id=s.id, player_id=p.id, present=True, source="poll"))
    await db.flush()

    again = await roster.register(db, 10, "Mario", "Rossi", date(1998, 3, 15), TODAY, username=None)
    assert again.id == p.id and again.registered and again.full_name == "Rossi Mario"
    assert await db.get(FieldAttendance, (s.id, p.id)) is not None


async def test_username_stored_lowercase_and_found_with_at(db: AsyncSession) -> None:
    p = await roster.get_or_create(db, 10, "Mario", None, TODAY, username="MarioR")
    assert p.username == "marior"
    assert await roster.by_username(db, "@MARIOR") is p
    await roster.get_or_create(db, 10, "Mario", None, TODAY, username=None)
    assert p.username is None and await roster.by_username(db, "marior") is None


async def test_username_moves_to_newest_owner(db: AsyncSession) -> None:
    old = await roster.get_or_create(db, 10, "Mario", None, TODAY, username="ace")
    new = await roster.get_or_create(db, 11, "Luca", None, TODAY, username="ace")
    assert old.username is None and new.username == "ace"
    assert await roster.by_username(db, "ace") is new


async def test_admin_edit_birthdate(db: AsyncSession) -> None:
    p = await make_player(db, 1)
    await roster.update_field(db, p.id, "birth", "02/07/2000", TODAY)
    assert p.birthdate == date(2000, 7, 2)
    with pytest.raises(roster.ValidationError):
        await roster.update_field(db, p.id, "birth", "nope", TODAY)


async def test_topic_set_replace_and_invalid(db: AsyncSession) -> None:
    assert await topics.get_topic(db, topics.PALESTRA) is None
    await topics.set_topic(db, topics.PALESTRA, 5)
    await topics.set_topic(db, topics.PALESTRA, 7)
    target = await topics.get_topic(db, topics.PALESTRA)
    assert target is not None and target.thread_id == 7
    with pytest.raises(ValueError):
        await topics.set_topic(db, "piscina", 1)


async def test_passaggi_role(db: AsyncSession) -> None:
    # The /imposta_topic usage reply is built from ROLES, so it lists passaggi too.
    assert topics.PASSAGGI in topics.ROLES
    await topics.set_topic(db, topics.PASSAGGI, 9)
    target = await topics.get_topic(db, topics.PASSAGGI)
    assert target is not None and target.thread_id == 9
