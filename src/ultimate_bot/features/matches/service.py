"""Matches recorded point by point: game stats per player, scores, spreadsheet import."""

import re
import unicodedata
from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from html import escape
from statistics import mean

from sqlalchemy import ColumnElement, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.config import (
    DEFAULT_TRAINING_LENGTH,
    EVENT_WEIGHTS,
    SCORER_OPEN_AFTER,
    SCORER_OPEN_BEFORE,
    TZ,
)
from ultimate_bot.db.models import (
    LINE_DEFENSE,
    LINE_OFFENSE,
    MATCH_FRIENDLY,
    MATCH_TOURNAMENT,
    MATCH_TRAINING,
    SESSION_SCHEDULED,
    TEAM_DARK,
    TEAM_LIGHT,
    FieldAttendance,
    Match,
    MatchPlayer,
    MatchPoint,
    Player,
    PointEvent,
    PointPlayer,
    TrainingSession,
)
from ultimate_bot.features.roster import service as roster

KINDS = [MATCH_TRAINING, MATCH_TOURNAMENT, MATCH_FRIENDLY]
KIND_LABELS = {
    MATCH_TRAINING: "Allenamento",
    MATCH_TOURNAMENT: "Torneo",
    MATCH_FRIENDLY: "Amichevole",
}
SCORE_CODE = "M"
CODES = list(EVENT_WEIGHTS)


# --- stats ---------------------------------------------------------------------------------


@dataclass
class GameStats:
    player: Player
    matches: set[int] = field(default_factory=set)
    points: int = 0  # points on the line; 0 also when lines were not recorded
    counts: Counter[str] = field(default_factory=Counter)
    hang_times: list[float] = field(default_factory=list)

    @property
    def played(self) -> int:
        return len(self.matches)

    @property
    def plus(self) -> int:
        return sum(EVENT_WEIGHTS[c] * n for c, n in self.counts.items() if EVENT_WEIGHTS[c] > 0)

    @property
    def minus(self) -> int:
        return sum(EVENT_WEIGHTS[c] * n for c, n in self.counts.items() if EVENT_WEIGHTS[c] < 0)

    @property
    def plus_minus(self) -> int:
        return self.plus + self.minus

    def per_match(self, value: int) -> float:
        return value / self.played if self.played else 0.0

    @property
    def mean_hang_time(self) -> float | None:
        return mean(self.hang_times) if self.hang_times else None


def _in_period(start: date, end: date, kinds: Collection[str]) -> tuple[ColumnElement[bool], ...]:
    return (Match.date >= start, Match.date <= end, Match.kind.in_(kinds))


async def player_game_stats(
    session: AsyncSession, start: date, end: date, kinds: Collection[str] = KINDS
) -> list[GameStats]:
    """Stats of every non-staff player who played in [start, end], best +/- first."""
    period = _in_period(start, end, kinds)
    players = {p.id: p for p in await roster.athletes(session)}
    stats: dict[int, GameStats] = {}

    def of(pid: int) -> GameStats | None:
        if pid not in players:
            return None
        return stats.setdefault(pid, GameStats(players[pid]))

    events = await session.execute(
        select(PointEvent.player_id, PointEvent.code, MatchPoint.match_id)
        .join(MatchPoint, MatchPoint.id == PointEvent.point_id)
        .join(Match, Match.id == MatchPoint.match_id)
        .where(*period)
    )
    for pid, code, mid in events.all():
        if (s := of(pid)) is not None:
            s.matches.add(mid)
            s.counts[code] += 1

    present = await session.execute(
        select(MatchPlayer.player_id, MatchPlayer.match_id)
        .join(Match, Match.id == MatchPlayer.match_id)
        .where(*period)
    )
    for pid, mid in present.all():
        if (s := of(pid)) is not None:
            s.matches.add(mid)

    lines = await session.execute(
        select(PointPlayer.player_id, MatchPoint.match_id)
        .join(MatchPoint, MatchPoint.id == PointPlayer.point_id)
        .join(Match, Match.id == MatchPoint.match_id)
        .where(*period)
    )
    for pid, mid in lines.all():
        if (s := of(pid)) is not None:
            s.matches.add(mid)
            s.points += 1

    pulls = await session.execute(
        select(MatchPoint.puller_id, MatchPoint.hang_time)
        .join(Match, Match.id == MatchPoint.match_id)
        .where(*period, MatchPoint.hang_time.is_not(None))
    )
    for puller, hang in pulls.all():
        # A pull alone does not make a played match: only line or events do.
        if puller in stats and hang is not None:
            stats[puller].hang_times.append(hang)

    return sorted(stats.values(), key=lambda s: (-s.plus_minus, s.player.sort_key))


def score(scored: Sequence[bool], finished: bool) -> tuple[int, int]:
    """(us, them) from each point's "we scored"; an open match's last point lost is in play."""
    if not finished and scored and not scored[-1]:
        scored = scored[:-1]
    us = sum(scored)
    return us, len(scored) - us


async def points_scored(session: AsyncSession, match_id: int) -> list[bool]:
    """Per point in order: True when someone of the team has a goal in it."""
    numbers = (
        await session.execute(
            select(MatchPoint.id).where(MatchPoint.match_id == match_id).order_by(MatchPoint.number)
        )
    ).scalars()
    goals = set(
        (
            await session.execute(
                select(PointEvent.point_id)
                .join(MatchPoint, MatchPoint.id == PointEvent.point_id)
                .where(MatchPoint.match_id == match_id, PointEvent.code == SCORE_CODE)
            )
        ).scalars()
    )
    return [pid in goals for pid in numbers]


async def match_score(session: AsyncSession, match: Match) -> tuple[int, int]:
    return score(await points_scored(session, match.id), match.finished)


async def matches_between(
    session: AsyncSession, start: date, end: date, kinds: Collection[str] = KINDS
) -> list[Match]:
    """Matches in the period, newest first."""
    result = await session.execute(
        select(Match)
        .where(*_in_period(start, end, kinds))
        .order_by(Match.date.desc(), Match.id.desc())
    )
    return list(result.scalars())


@dataclass(frozen=True)
class PointDetail:
    number: int
    line: str | None
    on_line: frozenset[int]
    events: dict[int, list[str]]  # player id -> codes in entry order
    puller_id: int | None
    hang_time: float | None
    scored: bool


async def match_points(session: AsyncSession, match_id: int) -> list[PointDetail]:
    points = list(
        (
            await session.execute(
                select(MatchPoint)
                .where(MatchPoint.match_id == match_id)
                .order_by(MatchPoint.number)
            )
        ).scalars()
    )
    ids = [p.id for p in points]
    on_line: dict[int, set[int]] = {}
    for point_id, pid in (
        await session.execute(
            select(PointPlayer.point_id, PointPlayer.player_id).where(PointPlayer.point_id.in_(ids))
        )
    ).all():
        on_line.setdefault(point_id, set()).add(pid)
    events: dict[int, dict[int, list[str]]] = {}
    for point_id, pid, code in (
        await session.execute(
            select(PointEvent.point_id, PointEvent.player_id, PointEvent.code)
            .where(PointEvent.point_id.in_(ids))
            .order_by(PointEvent.id)
        )
    ).all():
        events.setdefault(point_id, {}).setdefault(pid, []).append(code)
    return [
        PointDetail(
            number=p.number,
            line=p.line,
            on_line=frozenset(on_line.get(p.id, ())),
            events=events.get(p.id, {}),
            puller_id=p.puller_id,
            hang_time=p.hang_time,
            scored=any(SCORE_CODE in codes for codes in events.get(p.id, {}).values()),
        )
        for p in points
    ]


# --- import ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class ParsedPoint:
    line: str | None
    on_line: tuple[str, ...]  # sheet names
    events: tuple[tuple[str, str], ...]  # (sheet name, code)
    puller: str | None
    hang_time: float | None


@dataclass(frozen=True)
class ParsedMatch:
    key: str  # sheet name
    kind: str
    date: date
    tournament: str | None
    opponent: str | None
    finished: bool
    present: tuple[str, ...]  # sheet names
    points: tuple[ParsedPoint, ...]


@dataclass
class ImportReport:
    imported: Counter[str] = field(default_factory=Counter)  # kind -> matches
    unknown: Counter[str] = field(default_factory=Counter)  # sheet name -> events skipped
    warnings: list[str] = field(default_factory=list)


def normalize_name(name: str) -> str:
    """ "Cognome Nome" key: no accents, case or "(E)" suffix, single spaces."""
    plain = unicodedata.normalize("NFKD", name)
    plain = "".join(c for c in plain if not unicodedata.combining(c)).casefold()
    plain = re.sub(r"\(e\)\s*$", "", plain.strip())
    return " ".join(plain.split())


async def replace_imported(session: AsyncSession, parsed: Iterable[ParsedMatch]) -> ImportReport:
    """Store parsed sheets, each replacing the match imported before from the same sheet."""
    by_name = {normalize_name(p.full_name): p.id for p in await roster.registered_players(session)}
    report = ImportReport()

    def pid(name: str) -> int | None:
        return by_name.get(normalize_name(name))

    for pm in parsed:
        await session.execute(delete(Match).where(Match.source_key == pm.key))
        match = Match(
            kind=pm.kind,
            date=pm.date,
            tournament=pm.tournament,
            opponent=pm.opponent,
            finished=pm.finished,
            source_key=pm.key,
        )
        session.add(match)
        await session.flush()
        for player_id in {i for i in map(pid, pm.present) if i is not None}:
            session.add(MatchPlayer(match_id=match.id, player_id=player_id))
        for name in pm.present:
            if pid(name) is None:
                report.unknown.setdefault(name.strip(), 0)
        for number, pp in enumerate(pm.points, start=1):
            point = MatchPoint(
                match_id=match.id,
                number=number,
                line=pp.line,
                puller_id=pid(pp.puller) if pp.puller else None,
                hang_time=pp.hang_time,
            )
            session.add(point)
            await session.flush()
            for player_id in {i for i in map(pid, pp.on_line) if i is not None}:
                session.add(PointPlayer(point_id=point.id, player_id=player_id))
            for name, code in pp.events:
                if (event_player := pid(name)) is None:
                    report.unknown[name.strip()] += 1
                else:
                    session.add(PointEvent(point_id=point.id, player_id=event_player, code=code))
            for name in pp.on_line:
                if pid(name) is None:
                    report.unknown.setdefault(name.strip(), 0)
        report.imported[pm.kind] += 1
    await session.flush()
    return report


MAX_WARNINGS = 20  # keeps the reply under Telegram's 4096 characters


def format_import_report(
    report: ImportReport, estimated: list[str], empty: list[str], warnings: list[str]
) -> str:
    counts = ", ".join(
        f"{KIND_LABELS[kind]}: {report.imported[kind]}" for kind in KINDS if report.imported[kind]
    )
    lines = [f"📥 <b>Import completato</b> – {counts or 'nessuna partita'}"]
    if report.unknown:
        names = ", ".join(f"{escape(n)} ({c} eventi)" for n, c in sorted(report.unknown.items()))
        lines += ["", f"⚠️ <b>Nomi non riconosciuti</b>, eventi saltati: {names}"]
    if estimated:
        lines += ["", f"📅 <b>Data stimata</b>: {escape(', '.join(estimated))}"]
    if empty:
        lines += ["", f"Fogli vuoti saltati: {escape(', '.join(empty))}"]
    if warnings:
        lines += ["", "<b>Avvisi</b>", *(f"• {escape(w)}" for w in warnings[:MAX_WARNINGS])]
        if len(warnings) > MAX_WARNINGS:
            lines.append(f"… e altri {len(warnings) - MAX_WARNINGS}")
    return "\n".join(lines)


async def player_game_stats_of(
    session: AsyncSession, player: Player, start: date, end: date
) -> GameStats | None:
    return next(
        (s for s in await player_game_stats(session, start, end) if s.player.id == player.id),
        None,
    )


def decimal(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def format_game_line(s: GameStats | None) -> str:
    if s is None:
        return "🎯 Gioco: nessuna statistica di gioco nel periodo"
    c = s.counts
    return (
        f"🎯 Gioco: {s.played} partite – {c['M']} mete, {c['A']} assist, {c['D']} difese\n"
        f"➕➖ +/-: {s.plus_minus:+d} ({decimal(s.per_match(s.plus_minus))} a partita)"
    )


# --- editing (Mini App) ------------------------------------------------------------------------

LINES = (LINE_OFFENSE, LINE_DEFENSE)
TEAMS = (TEAM_LIGHT, TEAM_DARK)
MAX_HANG_TIME = 20.0  # seconds; anything longer is a typo


class MatchError(ValueError):
    """Invalid input from the scorer: shown to the admin, nothing is saved."""


@dataclass(frozen=True)
class PointInput:
    line: str | None
    players: frozenset[int]
    events: tuple[tuple[int, str], ...]  # (player id, code) in entry order
    puller_id: int | None
    hang_time: float | None


async def scorer_players(session: AsyncSession) -> list[Player]:
    """Who can appear in a match: registered players, staff excluded."""
    return [p for p in await roster.athletes(session) if p.registered]


def check_kind(kind: str) -> None:
    if kind not in KINDS:
        raise MatchError(f"Tipo partita sconosciuto: {kind}")


async def _check_players(session: AsyncSession, ids: Iterable[int]) -> None:
    known = {p.id for p in await scorer_players(session)}
    if unknown := set(ids) - known:
        raise MatchError(f"Giocatori sconosciuti: {sorted(unknown)}")


async def create_match(
    session: AsyncSession,
    client_id: str,
    kind: str,
    day: date,
    tournament: str | None,
    opponent: str | None,
    present: Collection[int],
) -> Match:
    """New match, or the one already created with this `client_id` (a retried request)."""
    existing = (
        await session.execute(select(Match).where(Match.client_id == client_id))
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    check_kind(kind)
    match = Match(
        kind=kind, date=day, tournament=tournament, opponent=opponent, client_id=client_id
    )
    session.add(match)
    await session.flush()
    await set_present(session, match.id, present)
    return match


async def update_match(
    session: AsyncSession,
    match: Match,
    kind: str,
    day: date,
    tournament: str | None,
    opponent: str | None,
    finished: bool,
) -> None:
    check_kind(kind)
    match.kind, match.date, match.finished = kind, day, finished
    match.tournament, match.opponent = tournament, opponent
    await session.flush()


async def set_present(
    session: AsyncSession,
    match_id: int,
    player_ids: Collection[int],
    teams: Mapping[int, str] | None = None,
) -> None:
    """Replace the present players and, for trainings, their light/dark team."""
    teams = teams or {}
    if bad := set(teams.values()) - set(TEAMS):
        raise MatchError(f"Squadra sconosciuta: {', '.join(sorted(bad))}")
    if absent := set(teams) - set(player_ids):
        raise MatchError(f"Squadra per giocatori non presenti: {sorted(absent)}")
    await _check_players(session, player_ids)
    await session.execute(delete(MatchPlayer).where(MatchPlayer.match_id == match_id))
    session.add_all(
        MatchPlayer(match_id=match_id, player_id=pid, team=teams.get(pid))
        for pid in set(player_ids)
    )
    await session.flush()


async def match_teams(session: AsyncSession, match_id: int) -> dict[int, str]:
    rows = await session.execute(
        select(MatchPlayer.player_id, MatchPlayer.team).where(
            MatchPlayer.match_id == match_id, MatchPlayer.team.is_not(None)
        )
    )
    return {pid: team for pid, team in rows.all() if team}


async def team_score(session: AsyncSession, match_id: int) -> tuple[int, int]:
    """(light, dark) of a training: each point goes to the team of whoever scored it."""
    teams = await match_teams(session, match_id)
    rows = await session.execute(
        select(PointEvent.point_id, PointEvent.player_id)
        .join(MatchPoint, MatchPoint.id == PointEvent.point_id)
        .where(MatchPoint.match_id == match_id, PointEvent.code == SCORE_CODE)
    )
    winners = {point: teams[pid] for point, pid in rows.all() if pid in teams}
    light = sum(team == TEAM_LIGHT for team in winners.values())
    return light, len(winners) - light


async def present_players(session: AsyncSession, match_id: int) -> list[int]:
    rows = await session.execute(
        select(MatchPlayer.player_id).where(MatchPlayer.match_id == match_id)
    )
    return sorted(rows.scalars())


async def training_present(session: AsyncSession, day: date) -> list[int]:
    """Registered non-staff players marked present at the field trainings of `day`.

    The Mini App's default: anyone else would be refused when the match is saved.
    """
    rows = await session.execute(
        select(FieldAttendance.player_id)
        .join(TrainingSession, TrainingSession.id == FieldAttendance.session_id)
        .where(
            TrainingSession.date == day,
            TrainingSession.status == SESSION_SCHEDULED,
            FieldAttendance.present.is_(True),
        )
    )
    eligible = {p.id for p in await scorer_players(session)}
    return sorted(set(rows.scalars()) & eligible)


async def _point_count(session: AsyncSession, match_id: int) -> int:
    rows = await session.execute(select(MatchPoint.number).where(MatchPoint.match_id == match_id))
    return len(rows.all())


async def _shift(session: AsyncSession, match_id: int, start: int, by: int) -> None:
    """Renumber points >= start by `by`, via negatives so the unique number never clashes."""
    where = (MatchPoint.match_id == match_id, MatchPoint.number >= start)
    await session.execute(update(MatchPoint).where(*where).values(number=-(MatchPoint.number + by)))
    await session.execute(
        update(MatchPoint)
        .where(MatchPoint.match_id == match_id, MatchPoint.number < 0)
        .values(number=-MatchPoint.number)
    )


async def put_point(session: AsyncSession, match_id: int, number: int, data: PointInput) -> None:
    """Replace point `number` with `data`, or append it right after the last one."""
    if number < 1 or number > await _point_count(session, match_id) + 1:
        raise MatchError(f"Punto {number} non valido: i punti vanno inseriti senza buchi.")
    if data.line not in (None, *LINES):
        raise MatchError(f"Linea sconosciuta: {data.line}")
    if bad := sorted({code for _, code in data.events} - set(EVENT_WEIGHTS)):
        raise MatchError(f"Codici sconosciuti: {', '.join(bad)}")
    if data.hang_time is not None and not 0 < data.hang_time <= MAX_HANG_TIME:
        raise MatchError(f"Hang-time fuori scala: {data.hang_time}")
    puller = [data.puller_id] if data.puller_id is not None else []
    await _check_players(session, {*data.players, *(pid for pid, _ in data.events), *puller})

    await session.execute(
        delete(MatchPoint).where(MatchPoint.match_id == match_id, MatchPoint.number == number)
    )
    point = MatchPoint(
        match_id=match_id,
        number=number,
        line=data.line,
        puller_id=data.puller_id,
        hang_time=data.hang_time,
    )
    session.add(point)
    await session.flush()
    session.add_all(PointPlayer(point_id=point.id, player_id=pid) for pid in data.players)
    session.add_all(
        PointEvent(point_id=point.id, player_id=pid, code=code) for pid, code in data.events
    )
    await session.flush()


async def delete_point(session: AsyncSession, match_id: int, number: int) -> None:
    deleted = await session.execute(
        delete(MatchPoint).where(MatchPoint.match_id == match_id, MatchPoint.number == number)
    )
    if not deleted.rowcount:  # type: ignore[attr-defined]
        raise MatchError(f"Punto {number} inesistente.")
    await _shift(session, match_id, number + 1, -1)
    await session.flush()


async def insert_point(session: AsyncSession, match_id: int, number: int) -> None:
    """Empty point at `number`; the points from `number` on move one place forward."""
    if number < 1 or number > await _point_count(session, match_id) + 1:
        raise MatchError(f"Punto {number} non valido.")
    await _shift(session, match_id, number, 1)
    session.add(MatchPoint(match_id=match_id, number=number))
    await session.flush()


async def training_in_progress(session: AsyncSession, at: datetime) -> bool:
    """True around a scheduled field training of `at`'s day (see SCORER_OPEN_BEFORE/AFTER).

    shortcut: a window running past midnight is not carried to the next day, fine for evening
    trainings; extend to the previous day if a training ever ends after 23:00.
    """
    result = await session.execute(
        select(TrainingSession).where(
            TrainingSession.date == at.date(), TrainingSession.status == SESSION_SCHEDULED
        )
    )
    for training in result.scalars():
        start = datetime.combine(training.date, training.start_time, tzinfo=TZ)
        end = (
            datetime.combine(training.date, training.end_time, tzinfo=TZ)
            if training.end_time
            else start + DEFAULT_TRAINING_LENGTH
        )
        if start - SCORER_OPEN_BEFORE <= at <= end + SCORER_OPEN_AFTER:
            return True
    return False


async def can_score_at_training(session: AsyncSession, telegram_user_id: int, at: datetime) -> bool:
    """Registered players may use the scorer during a training; admins are checked elsewhere."""
    registered = await session.scalar(
        select(Player.registered).where(Player.telegram_user_id == telegram_user_id)
    )
    return bool(registered) and await training_in_progress(session, at)
