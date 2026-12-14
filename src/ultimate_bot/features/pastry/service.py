"""Pastry duty list: who has to bring pastries and why."""

from datetime import date
from html import escape

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.core.mention import mention_player
from ultimate_bot.core.timeutil import utcnow_naive
from ultimate_bot.db.models import PastryDuty, Player

BIRTHDAY_REASON = "compleanno"
MISSED_VOTE_REASON = "sondaggio"
REASON_MAX = 100


async def add(
    session: AsyncSession, player_id: int, reason: str, today: date, created_by: int | None
) -> PastryDuty:
    reason = " ".join(reason.split())[:REASON_MAX]
    if not reason:
        raise ValueError("Il motivo non può essere vuoto.")
    entry = PastryDuty(player_id=player_id, reason=reason, created_on=today, created_by=created_by)
    session.add(entry)
    await session.flush()
    return entry


async def add_birthday(session: AsyncSession, player_id: int, today: date) -> bool:
    """Idempotent per day, so a re-run of the birthday job does not duplicate entries."""
    exists = await session.execute(
        select(PastryDuty.id).where(
            PastryDuty.player_id == player_id,
            PastryDuty.reason == BIRTHDAY_REASON,
            PastryDuty.created_on == today,
        )
    )
    if exists.first() is not None:
        return False
    await add(session, player_id, BIRTHDAY_REASON, today, None)
    return True


async def settle(session: AsyncSession, entry_id: int) -> PastryDuty | None:
    entry = await session.get(PastryDuty, entry_id)
    if entry is None or entry.done_at is not None:
        return None
    entry.done_at = utcnow_naive()
    return entry


async def open_entries(session: AsyncSession) -> list[tuple[PastryDuty, Player]]:
    result = await session.execute(
        select(PastryDuty, Player)
        .join(Player, Player.id == PastryDuty.player_id)
        .where(PastryDuty.done_at.is_(None))
        .order_by(PastryDuty.created_on, PastryDuty.id)
    )
    return [(entry, player) for entry, player in result.all()]


def format_list(entries: list[tuple[PastryDuty, Player]], with_mentions: bool) -> str:
    lines = [
        f"• {mention_player(p) if with_mentions else escape(p.full_name)} ({escape(e.reason)})"
        for e, p in entries
    ]
    return "\n".join(lines)
