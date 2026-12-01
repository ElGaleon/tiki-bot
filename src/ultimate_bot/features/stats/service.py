"""Attendance statistics for a date range, rankings and monthly winners."""

from dataclasses import dataclass
from datetime import date, timedelta
from html import escape

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.core.timeutil import fmt_date, week_monday
from ultimate_bot.db.models import SESSION_SCHEDULED, FieldAttendance, Player
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.gym import service as gym
from ultimate_bot.features.roster import service as roster


@dataclass(frozen=True)
class PlayerStats:
    player: Player
    field_present: int
    field_held: int
    gym_count: int
    gym_pct: float | None

    @property
    def field_pct(self) -> float | None:
        return self.field_present / self.field_held if self.field_held else None


async def compute(session: AsyncSession, start: date, end: date, today: date) -> list[PlayerStats]:
    """Stats per player known by `end`. A session is held once it is past or its poll closed."""
    held_rows = await session.execute(
        select(Session.id, Session.date).where(
            Session.status == SESSION_SCHEDULED,
            Session.date >= start,
            Session.date <= end,
            or_(Session.date < today, Session.poll_closed.is_(True)),
        )
    )
    held = dict(held_rows.all())
    present_rows = await session.execute(
        select(FieldAttendance.player_id, FieldAttendance.session_id).where(
            FieldAttendance.present.is_(True), FieldAttendance.session_id.in_(held.keys())
        )
    )
    present: dict[int, int] = {}
    for pid, _sid in present_rows.all():
        present[pid] = present.get(pid, 0) + 1

    # Whole ISO weeks around the range, so capped weekly percentages see every day.
    gym_dates = await gym.checkin_dates(
        session, week_monday(start), week_monday(end) + timedelta(days=6)
    )

    out: list[PlayerStats] = []
    for p in await roster.list_players(session):
        if p.joined_on > end:
            continue
        dates = gym_dates.get(p.id, [])
        out.append(
            PlayerStats(
                player=p,
                field_present=present.get(p.id, 0),
                field_held=sum(1 for d in held.values() if d >= p.joined_on),
                gym_count=sum(1 for d in dates if start <= d <= end),
                gym_pct=gym.weekly_percentage(dates, start, end, today, p.joined_on),
            )
        )
    return out


def winners(stats: list[PlayerStats], field: bool) -> list[PlayerStats]:
    """Players with the max absolute count; ties all win, nobody if the max is 0."""

    def value(s: PlayerStats) -> int:
        return s.field_present if field else s.gym_count

    best = max((value(s) for s in stats), default=0)
    return [s for s in stats if value(s) == best] if best > 0 else []


def _pct(value: float | None) -> str:
    return "n/d" if value is None else f"{value:.0%}"


def format_report(stats: list[PlayerStats], start: date, end: date, title: str) -> str:
    lines = [f"📊 <b>{escape(title)}</b>", f"<i>{fmt_date(start)} – {fmt_date(end)}</i>", ""]
    if not stats:
        return "\n".join([*lines, "Nessun giocatore registrato."])
    lines.append("🥏 <b>Campo</b>")
    by_field = sorted(stats, key=lambda s: (-s.field_present, s.player.full_name))
    for i, s in enumerate(by_field, 1):
        lines.append(
            f"{i}. {escape(s.player.full_name)} – {s.field_present}/{s.field_held}"
            f" ({_pct(s.field_pct)})"
        )
    lines += ["", "🏋️ <b>Palestra</b>"]
    by_gym = sorted(stats, key=lambda s: (-s.gym_count, s.player.full_name))
    for i, s in enumerate(by_gym, 1):
        lines.append(
            f"{i}. {escape(s.player.full_name)} – {s.gym_count} (obiettivo {_pct(s.gym_pct)})"
        )
    return "\n".join(lines)
