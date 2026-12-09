from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import make_player
from tests.scenarios.coverage import covers
from ultimate_bot.db.models import (
    LINE_DEFENSE,
    MATCH_TOURNAMENT,
    MATCH_TRAINING,
    Match,
    MatchPlayer,
    MatchPoint,
    Player,
    PointEvent,
    PointPlayer,
)
from ultimate_bot.features.matches import service

CAP = "match-stats"
DAY = date(2026, 11, 10)
SEASON = (date(2026, 9, 1), date(2027, 6, 30))

Point = list[tuple[Player, str]]


async def add_match(
    db: AsyncSession,
    points: list[Point],
    *,
    kind: str = MATCH_TRAINING,
    day: date = DAY,
    finished: bool = True,
    lines: list[list[Player]] | None = None,
) -> Match:
    match = Match(kind=kind, date=day, finished=finished)
    db.add(match)
    await db.flush()
    for number, events in enumerate(points, start=1):
        point = MatchPoint(match_id=match.id, number=number)
        db.add(point)
        await db.flush()
        for player, code in events:
            db.add(PointEvent(point_id=point.id, player_id=player.id, code=code))
        for player in (lines or [])[number - 1] if lines else []:
            db.add(PointPlayer(point_id=point.id, player_id=player.id))
    await db.flush()
    return match


@covers(CAP, "Registro delle partite", "Punto di torneo completo")
async def test_full_tournament_point(db: AsyncSession) -> None:
    team = [await make_player(db, i, f"N{i}", f"C{i}") for i in range(1, 8)]
    rossi, verdi, bianchi = team[0], team[1], team[2]
    match = Match(kind=MATCH_TOURNAMENT, date=DAY, tournament="SerieA", opponent="Padova")
    db.add(match)
    await db.flush()
    for n in range(1, 4):
        db.add(MatchPoint(match_id=match.id, number=n))
    point = MatchPoint(
        match_id=match.id, number=4, line=LINE_DEFENSE, puller_id=rossi.id, hang_time=7.88
    )
    db.add(point)
    await db.flush()
    db.add_all(PointPlayer(point_id=point.id, player_id=p.id) for p in team)
    db.add(PointEvent(point_id=point.id, player_id=bianchi.id, code="M"))
    db.add(PointEvent(point_id=point.id, player_id=verdi.id, code="A"))
    await db.flush()

    fourth = (await service.match_points(db, match.id))[3]
    assert fourth.number == 4 and len(fourth.on_line) == 7
    assert fourth.puller_id == rossi.id and fourth.hang_time == 7.88
    assert fourth.events == {bianchi.id: ["M"], verdi.id: ["A"]} and fourth.scored


@covers(CAP, "Registro delle partite", "Allenamento senza linee")
async def test_training_without_lines(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    await add_match(db, [[(mario, "M")], [(mario, "A")]])
    [stats] = await service.player_game_stats(db, *SEASON)
    assert stats.played == 1 and stats.points == 0 and stats.plus == 2


@covers(CAP, "Codici degli eventi", "Eventi multipli nello stesso punto")
async def test_repeated_codes_in_one_point(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    await add_match(db, [[(mario, "D"), (mario, "S"), (mario, "S")]])
    [stats] = await service.player_game_stats(db, *SEASON)
    assert stats.plus_minus == 4


@covers(CAP, "Punteggio della partita", "Partita finita")
async def test_finished_score(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    goals = [True, False, True, True, False, True, False, True, True, False, True]
    match = await add_match(db, [[(mario, "M")] if g else [] for g in goals])
    assert await service.match_score(db, match) == (7, 4)


@covers(CAP, "Punteggio della partita", "Partita in corso")
async def test_open_match_score(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    goals = [True, False, True, True, False]
    match = await add_match(db, [[(mario, "M")] if g else [] for g in goals], finished=False)
    assert await service.match_score(db, match) == (3, 1)
    assert service.score([True, False], finished=False) == (1, 0)
    assert service.score([], finished=False) == (0, 0)


@covers(CAP, "Statistiche di gioco per giocatore", "Calcolo per un giocatore")
async def test_player_stats(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    luca = await make_player(db, 2, "Luca", "Bianchi")
    await add_match(db, [[(mario, "M"), (mario, "A")], [(mario, "E")]], lines=[[mario, luca], []])
    await add_match(db, [[(mario, "M")], [(mario, "D")]], day=date(2026, 11, 12))
    await add_match(db, [[(mario, "M")]], day=date(2026, 8, 1))  # before the period
    by_name = {s.player.full_name: s for s in await service.player_game_stats(db, *SEASON)}
    s = by_name["Rossi Mario"]
    assert (s.played, s.plus, s.minus, s.plus_minus) == (2, 5, -2, 3)
    assert s.per_match(s.plus_minus) == 1.5 and s.counts["M"] == 2 and s.points == 1
    assert by_name["Bianchi Luca"].played == 1 and by_name["Bianchi Luca"].plus_minus == 0


@covers(CAP, "Statistiche di gioco per giocatore", "Presente senza eventi")
async def test_present_without_events_counts(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    first = await add_match(db, [[(mario, "M"), (mario, "A")]])
    second = await add_match(db, [[]], day=date(2026, 11, 12))
    db.add_all(MatchPlayer(match_id=m.id, player_id=mario.id) for m in (first, second))
    await db.flush()
    [stats] = await service.player_game_stats(db, *SEASON)
    assert (stats.played, stats.plus, stats.per_match(stats.plus)) == (2, 2, 1.0)


@covers(CAP, "Statistiche di gioco per giocatore", "Filtro per tipo")
async def test_kind_filter(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    await add_match(db, [[(mario, "M")]])
    assert await service.player_game_stats(db, *SEASON, kinds=[MATCH_TOURNAMENT]) == []


async def test_staff_excluded_and_hang_time(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    coach = await make_player(db, 2, "Ada", "Coach")
    coach.staff = True
    match = await add_match(db, [[(mario, "F"), (coach, "M")]])
    rows = await db.execute(select(MatchPoint).where(MatchPoint.match_id == match.id))
    point = rows.scalar_one()
    point.puller_id, point.hang_time = mario.id, 6.0
    await db.flush()
    [stats] = await service.player_game_stats(db, *SEASON)
    assert stats.player.id == mario.id and stats.mean_hang_time == 6.0


def test_normalize_name() -> None:
    assert service.normalize_name("  Vlieghe  Aäron (E) ") == "vlieghe aaron"
    assert service.normalize_name("Querzè Mattia") == service.normalize_name("querze mattia")
