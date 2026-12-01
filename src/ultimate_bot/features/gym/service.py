"""Gym attendance from photos: one check-in per player per day, weekly target 2."""

from collections import Counter
from collections.abc import Iterable
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.config import GYM_WEEKLY_TARGET
from ultimate_bot.core.timeutil import counted_weeks, week_monday
from ultimate_bot.db.models import SOURCE_ADMIN, SOURCE_PHOTO, GymCheckin


async def checkin(
    session: AsyncSession, player_id: int, day: date, message_id: int | None = None
) -> bool:
    """Record a photo check-in. False if the player already has one that day."""
    if await session.get(GymCheckin, (player_id, day)) is not None:
        return False
    session.add(
        GymCheckin(player_id=player_id, date=day, message_id=message_id, source=SOURCE_PHOTO)
    )
    await session.flush()
    return True


async def toggle_admin(session: AsyncSession, player_id: int, day: date) -> bool:
    """Add or remove a check-in as admin. Returns True if the day now counts."""
    row = await session.get(GymCheckin, (player_id, day))
    if row is not None:
        await session.delete(row)
        await session.flush()
        return False
    session.add(GymCheckin(player_id=player_id, date=day, source=SOURCE_ADMIN))
    await session.flush()
    return True


async def checkin_dates(
    session: AsyncSession, start: date, end: date, player_id: int | None = None
) -> dict[int, list[date]]:
    query = select(GymCheckin.player_id, GymCheckin.date).where(
        GymCheckin.date >= start, GymCheckin.date <= end
    )
    if player_id is not None:
        query = query.where(GymCheckin.player_id == player_id)
    out: dict[int, list[date]] = {}
    for pid, day in (await session.execute(query)).all():
        out.setdefault(pid, []).append(day)
    return out


def weekly_percentage(
    dates: Iterable[date], start: date, end: date, today: date, since: date
) -> float | None:
    """Share of the weekly target met, each week capped at 100%. None = no counted week.

    `dates` must cover every day of the counted weeks (weeks may stick out of [start, end]).
    """
    weeks = counted_weeks(start, end, today, since)
    if not weeks:
        return None
    per_week = Counter(week_monday(d) for d in dates)
    done = sum(min(per_week[w], GYM_WEEKLY_TARGET) for w in weeks)
    return done / (GYM_WEEKLY_TARGET * len(weeks))
