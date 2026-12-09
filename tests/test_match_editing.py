from datetime import date, time

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import make_player
from tests.scenarios.coverage import covers
from ultimate_bot.db.models import (
    MATCH_TOURNAMENT,
    MATCH_TRAINING,
    SOURCE_ADMIN,
    FieldAttendance,
    Match,
    MatchPoint,
    Player,
    TrainingSession,
)
from ultimate_bot.features.matches import service
from ultimate_bot.features.matches.service import MatchError, PointInput

CAP = "match-scoring"
DAY = date(2026, 11, 10)
SEASON = (date(2026, 9, 1), date(2027, 6, 30))


def point(*events: tuple[Player, str], line: str | None = "O") -> PointInput:
    players = frozenset(p.id for p, _ in events)
    return PointInput(line, players, tuple((p.id, c) for p, c in events), None, None)


async def new_match(db: AsyncSession, kind: str = MATCH_TRAINING, cid: str = "c1") -> Match:
    return await service.create_match(db, cid, kind, DAY, None, None, [])


async def numbers_and_codes(db: AsyncSession, match: Match) -> list[tuple[int, list[str]]]:
    details = await service.match_points(db, match.id)
    return [(d.number, sorted(c for codes in d.events.values() for c in codes)) for d in details]


@covers(CAP, "Presenti della partita", "Presenti di un torneo")
async def test_tournament_present_players(db: AsyncSession) -> None:
    team = [await make_player(db, i, f"N{i}", f"C{i}") for i in range(1, 13)]
    match = await service.create_match(
        db, "c1", MATCH_TOURNAMENT, DAY, "SerieA", "Padova", [p.id for p in team]
    )
    assert await service.present_players(db, match.id) == sorted(p.id for p in team)
    stats = await service.player_game_stats(db, *SEASON)
    assert len(stats) == 12 and all(s.played == 1 for s in stats)


@covers(CAP, "Presenti della partita", "Presenti dal sondaggio")
async def test_training_present_comes_from_field_attendance(db: AsyncSession) -> None:
    rossi = await make_player(db, 1)
    bianchi = await make_player(db, 2, "Luca", "Bianchi")
    verdi = await make_player(db, 3, "Giulia", "Verdi")
    session = TrainingSession(date=DAY, start_time=time(20), location_name="X")
    db.add(session)
    await db.flush()
    for p, present in ((rossi, True), (bianchi, True), (verdi, False)):
        row = FieldAttendance(
            session_id=session.id, player_id=p.id, present=present, source=SOURCE_ADMIN
        )
        db.add(row)
    await db.flush()
    assert await service.training_present(db, DAY) == [rossi.id, bianchi.id]
    assert await service.training_present(db, date(2026, 11, 11)) == []


async def test_create_is_idempotent_and_checks_kind(db: AsyncSession) -> None:
    first = await new_match(db)
    assert (await new_match(db)).id == first.id
    with pytest.raises(MatchError):
        await new_match(db, kind="calcetto", cid="c2")


@covers(CAP, "Invio ripetuto senza duplicati", "Risposta persa")
async def test_resent_point_is_not_duplicated(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    match = await new_match(db)
    for _ in range(4):
        await service.put_point(db, match.id, 1, point())
    await service.put_point(db, match.id, 2, point())
    await service.put_point(db, match.id, 2, point((mario, "M")))
    await service.put_point(db, match.id, 2, point((mario, "M")))
    assert await numbers_and_codes(db, match) == [(1, []), (2, ["M"])]


@covers(CAP, "Correzione di partite salvate", "Correzione da video")
async def test_video_correction_moves_the_goal(db: AsyncSession) -> None:
    rossi = await make_player(db, 1)
    verdi = await make_player(db, 2, "Giulia", "Verdi")
    match = await new_match(db)
    await service.put_point(db, match.id, 1, point((rossi, "M")))
    await service.put_point(db, match.id, 1, point((verdi, "M")))
    by_name = {s.player.full_name: s for s in await service.player_game_stats(db, *SEASON)}
    assert by_name["Verdi Giulia"].counts["M"] == 1 and "Rossi Mario" not in by_name


@covers(CAP, "Correzione di partite salvate", "Eliminazione di un punto")
async def test_delete_renumbers(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    match = await new_match(db)
    for n in range(1, 11):
        await service.put_point(db, match.id, n, point(*[(mario, "M")] * (n % 2)))
    await service.delete_point(db, match.id, 3)
    result = await numbers_and_codes(db, match)
    assert [n for n, _ in result] == list(range(1, 10))
    assert result[2] == (3, [])  # old point 4 (even: no goal)
    assert result[3] == (4, ["M"])  # old point 5
    with pytest.raises(MatchError):
        await service.delete_point(db, match.id, 10)


async def test_insert_point_shifts_and_no_gaps(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    match = await new_match(db)
    await service.put_point(db, match.id, 1, point((mario, "M")))
    await service.put_point(db, match.id, 2, point((mario, "A")))
    await service.insert_point(db, match.id, 2)
    assert await numbers_and_codes(db, match) == [(1, ["M"]), (2, []), (3, ["A"])]
    with pytest.raises(MatchError):
        await service.put_point(db, match.id, 5, point())


async def test_point_validation(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    coach = await make_player(db, 2, "Ada", "Coach")
    coach.staff = True
    match = await new_match(db)
    bad = [
        point((mario, "X")),
        point(line="Z"),
        point((coach, "M")),
        PointInput(None, frozenset(), (), mario.id, 25.0),
    ]
    for data in bad:
        with pytest.raises(MatchError):
            await service.put_point(db, match.id, 1, data)
    count = await db.execute(select(func.count()).select_from(MatchPoint))
    assert count.scalar_one() == 0


@covers(CAP, "Correzione di partite salvate", "Data stimata corretta")
async def test_corrected_date_moves_stats(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    match = await new_match(db)
    await service.put_point(db, match.id, 1, point((mario, "M")))
    await service.update_match(db, match, MATCH_TRAINING, date(2026, 8, 1), None, None, True)
    assert await service.player_game_stats(db, *SEASON) == []
    assert len(await service.player_game_stats(db, date(2026, 7, 1), date(2026, 8, 31))) == 1


@covers(CAP, "Fine partita", "Chiusura")
async def test_closing_counts_last_point(db: AsyncSession) -> None:
    mario = await make_player(db, 1)
    match = await new_match(db)
    await service.put_point(db, match.id, 1, point((mario, "M")))
    await service.put_point(db, match.id, 2, point())
    assert await service.match_score(db, match) == (1, 0)
    await service.update_match(db, match, MATCH_TRAINING, DAY, None, None, True)
    assert await service.match_score(db, match) == (1, 1)
