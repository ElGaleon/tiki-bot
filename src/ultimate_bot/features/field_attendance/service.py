"""Field attendance: poll answers, admin corrections, poll lifecycle state."""

from collections.abc import Sequence
from datetime import date
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.config import MISSED_VOTES_LIMIT
from ultimate_bot.core.timeutil import utcnow_naive
from ultimate_bot.db.models import (
    BY_SURNAME,
    SESSION_SCHEDULED,
    SOURCE_ADMIN,
    SOURCE_POLL,
    FieldAttendance,
    Player,
)
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.pastry import service as pastry

OPTIONS = ("✅ Presente", "❌ Assente")
PRESENT_OPTION = 0


async def session_by_poll(session: AsyncSession, poll_id: str) -> Session | None:
    result = await session.execute(select(Session).where(Session.poll_id == poll_id))
    return result.scalar_one_or_none()


async def record_poll_answer(
    session: AsyncSession, training: Session, player_id: int, option_ids: Sequence[int]
) -> bool:
    """Apply a poll answer. Returns False when ignored (closed, cancelled, admin override)."""
    if training.poll_closed or training.status != SESSION_SCHEDULED:
        return False
    row = await session.get(FieldAttendance, (training.id, player_id))
    if row is not None and row.source == SOURCE_ADMIN:
        return False
    if not option_ids:  # vote retracted
        if row is not None:
            await session.delete(row)
        return True
    present = option_ids[0] == PRESENT_OPTION
    if row is None:
        session.add(
            FieldAttendance(
                session_id=training.id, player_id=player_id, present=present, source=SOURCE_POLL
            )
        )
    else:
        row.present, row.updated_at = present, utcnow_naive()
    await session.flush()
    return True


async def toggle_admin(
    session: AsyncSession, session_id: int, player_id: int, admin_user_id: int
) -> bool:
    """Flip a player's presence as admin (no answer -> present). Returns the new value."""
    row = await session.get(FieldAttendance, (session_id, player_id))
    if row is None:
        row = FieldAttendance(session_id=session_id, player_id=player_id, present=True)
        session.add(row)
    else:
        row.present = not row.present
    row.source, row.updated_by, row.updated_at = SOURCE_ADMIN, admin_user_id, utcnow_naive()
    await session.flush()
    return row.present


async def present_ids(session: AsyncSession, session_id: int) -> set[int]:
    result = await session.execute(
        select(FieldAttendance.player_id).where(
            FieldAttendance.session_id == session_id, FieldAttendance.present.is_(True)
        )
    )
    return set(result.scalars())


async def non_voters(session: AsyncSession, session_id: int) -> list[Player]:
    """Registered non-staff players with no answer (nor admin entry) for the session."""
    answered = select(FieldAttendance.player_id).where(FieldAttendance.session_id == session_id)
    result = await session.execute(
        select(Player)
        .where(Player.registered.is_(True), Player.staff.is_(False), Player.id.not_in(answered))
        .order_by(*BY_SURNAME)
    )
    return list(result.scalars())


class MissedVote(NamedTuple):
    player: Player
    strikes: int  # strikes after this poll; 0 when the pastry penalty was just assigned
    penalized: bool


async def apply_missed_votes(
    session: AsyncSession, training: Session, today: date
) -> list[MissedVote]:
    """Give a strike to every non-voter of a closing session; the last one costs pastries.

    Call once, in the transaction that sets `poll_closed`. Cancelled sessions give no strikes.
    """
    if training.status != SESSION_SCHEDULED:
        return []
    result = []
    for player in await non_voters(session, training.id):
        penalized = player.missed_votes + 1 >= MISSED_VOTES_LIMIT
        player.missed_votes = 0 if penalized else player.missed_votes + 1
        if penalized:
            await pastry.add(session, player.id, pastry.MISSED_VOTE_REASON, today, None)
        result.append(MissedVote(player, player.missed_votes, penalized))
    return result


async def needing_poll(session: AsyncSession, day: date) -> list[Session]:
    result = await session.execute(
        select(Session)
        .where(Session.date == day, Session.status == SESSION_SCHEDULED, Session.poll_id.is_(None))
        .order_by(Session.start_time)
    )
    return list(result.scalars())


async def open_polls(session: AsyncSession, up_to: date | None = None) -> list[Session]:
    query = select(Session).where(Session.poll_id.is_not(None), Session.poll_closed.is_(False))
    if up_to is not None:
        query = query.where(Session.date <= up_to)
    result = await session.execute(query.order_by(Session.date, Session.start_time))
    return list(result.scalars())


async def poll_results(
    session: AsyncSession, session_id: int
) -> tuple[list[Player], list[Player], list[Player]]:
    """(present, absent, non-voters) of a session; admin corrections are already in the rows."""
    rows = await session.execute(
        select(Player, FieldAttendance.present)
        .join(FieldAttendance, FieldAttendance.player_id == Player.id)
        .where(FieldAttendance.session_id == session_id)
        .order_by(*BY_SURNAME)
    )
    answers = rows.all()
    present = [p for p, is_present in answers if is_present]
    absent = [p for p, is_present in answers if not is_present]
    return present, absent, await non_voters(session, session_id)
