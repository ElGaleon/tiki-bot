"""Attendance statistics for a date range, rankings and monthly winners."""

from collections import Counter
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from html import escape

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.core.timeutil import fmt_date, iso_weeks, week_monday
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


def _held(start: date, end: date, today: date) -> tuple[ColumnElement[bool], ...]:
    """A session is held when not cancelled and past, or its poll closed."""
    return (
        Session.status == SESSION_SCHEDULED,
        Session.date >= start,
        Session.date <= end,
        or_(Session.date < today, Session.poll_closed.is_(True)),
    )


async def compute(session: AsyncSession, start: date, end: date, today: date) -> list[PlayerStats]:
    """Stats per player known by `end`."""
    held = list(
        (await session.execute(select(Session.id).where(*_held(start, end, today)))).scalars()
    )
    present_rows = await session.execute(
        select(FieldAttendance.player_id, FieldAttendance.session_id).where(
            FieldAttendance.present.is_(True), FieldAttendance.session_id.in_(held)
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
    for p in await roster.athletes(session):
        if p.joined_on > end:
            continue
        dates = gym_dates.get(p.id, [])
        out.append(
            PlayerStats(
                player=p,
                field_present=present.get(p.id, 0),
                # Same denominator for everyone: presences only count in `held`, so <= 100%.
                field_held=len(held),
                gym_count=sum(1 for d in dates if start <= d <= end),
                gym_pct=gym.weekly_percentage(dates, start, end, today),
            )
        )
    return out


async def field_presence_dates(
    session: AsyncSession,
    start: date,
    end: date,
    today: date,
    player_ids: Collection[int] | None = None,
) -> list[date]:
    """One date per field presence in held sessions, for all athletes or the given ones."""
    query = (
        select(Session.date)
        .join(FieldAttendance, FieldAttendance.session_id == Session.id)
        .join(Player, Player.id == FieldAttendance.player_id)
        .where(
            FieldAttendance.present.is_(True), Player.staff.is_(False), *_held(start, end, today)
        )
    )
    if player_ids is not None:
        query = query.where(FieldAttendance.player_id.in_(player_ids))
    return list((await session.execute(query)).scalars())


@dataclass(frozen=True)
class PlayerHistory:
    trainings: list[tuple[Session, bool]]  # held sessions of the period, present?
    gym_dates: list[date]


async def player_history(
    session: AsyncSession, player: Player, start: date, end: date, today: date
) -> PlayerHistory:
    held = await session.execute(
        select(Session).where(*_held(start, end, today)).order_by(Session.date, Session.start_time)
    )
    trainings = list(held.scalars())
    present = await session.execute(
        select(FieldAttendance.session_id).where(
            FieldAttendance.player_id == player.id,
            FieldAttendance.present.is_(True),
            FieldAttendance.session_id.in_([t.id for t in trainings]),
        )
    )
    present_ids = set(present.scalars())
    gym_dates = (await gym.checkin_dates(session, start, end, player.id)).get(player.id, [])
    return PlayerHistory([(t, t.id in present_ids) for t in trainings], sorted(gym_dates))


def weekly_totals(dates: Iterable[date], start: date, end: date) -> list[tuple[date, int]]:
    """(Monday, count) for every ISO week touching [start, end], empty weeks included."""
    per_week = Counter(week_monday(d) for d in dates)
    monday, last = week_monday(start), week_monday(end)
    out: list[tuple[date, int]] = []
    while monday <= last:
        out.append((monday, per_week[monday]))
        monday += timedelta(days=7)
    return out


def gym_slots(dates: Iterable[date]) -> dict[date, list[date]]:
    """Monday -> that week's check-in days in order: [0] is Pale 1, [1] Pale 2, the rest extra."""
    out: dict[date, list[date]] = {}
    for d in sorted(dates):
        out.setdefault(week_monday(d), []).append(d)
    return out


@dataclass(frozen=True)
class AttendanceSheet:
    players: list[Player]
    trainings: list[Session]
    present: set[tuple[int, int]]  # (player_id, session_id)
    weeks: list[date]  # Mondays of the ISO weeks of the period
    gym: dict[int, dict[date, list[date]]]  # player_id -> Monday -> check-in days
    stats: dict[int, PlayerStats]  # player_id -> the period's stats, as /stats computes them


async def attendance_sheet(
    session: AsyncSession, start: date, end: date, today: date
) -> AttendanceSheet:
    held = await session.execute(
        select(Session).where(*_held(start, end, today)).order_by(Session.date, Session.start_time)
    )
    trainings = list(held.scalars())
    rows = await session.execute(
        select(FieldAttendance.player_id, FieldAttendance.session_id).where(
            FieldAttendance.present.is_(True),
            FieldAttendance.session_id.in_([t.id for t in trainings]),
        )
    )
    weeks = iso_weeks(start, end)
    gym_dates = (
        await gym.checkin_dates(session, weeks[0], weeks[-1] + timedelta(days=6)) if weeks else {}
    )
    period_stats = await compute(session, start, end, today)
    return AttendanceSheet(
        players=[s.player for s in period_stats],
        trainings=trainings,
        present={(pid, sid) for pid, sid in rows.all()},
        weeks=weeks,
        gym={pid: gym_slots(days) for pid, days in gym_dates.items()},
        stats={s.player.id: s for s in period_stats},
    )


def group_field(rows: Iterable[PlayerStats]) -> tuple[int, int, float | None]:
    """Team field total: presences, trainings due (held trainings x players), share."""
    rows = list(rows)
    present = sum(s.field_present for s in rows)
    due = sum(s.field_held for s in rows)
    return present, due, (present / due if due else None)


def group_gym(rows: Iterable[PlayerStats]) -> tuple[int, float | None]:
    """Team gym total: check-ins and the mean weekly-target share of players who have one."""
    rows = list(rows)
    shares = [s.gym_pct for s in rows if s.gym_pct is not None]
    return sum(s.gym_count for s in rows), (sum(shares) / len(shares) if shares else None)


def winners(stats: list[PlayerStats], field: bool) -> list[PlayerStats]:
    """Players with the max absolute count; ties all win, nobody if the max is 0."""

    def value(s: PlayerStats) -> int:
        return s.field_present if field else s.gym_count

    best = max((value(s) for s in stats), default=0)
    return [s for s in stats if value(s) == best] if best > 0 else []


def pct(value: float | None) -> str:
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
            f" ({pct(s.field_pct)})"
        )
    lines += ["", "🏋️ <b>Palestra</b>"]
    by_gym = sorted(stats, key=lambda s: (-s.gym_count, s.player.full_name))
    for i, s in enumerate(by_gym, 1):
        lines.append(
            f"{i}. {escape(s.player.full_name)} – {s.gym_count} (obiettivo {pct(s.gym_pct)})"
        )
    return "\n".join(lines)
