from datetime import date
from typing import Any

from openpyxl import Workbook
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import make_player
from tests.scenarios.coverage import covers
from ultimate_bot.db.models import (
    LINE_DEFENSE,
    LINE_OFFENSE,
    MATCH_FRIENDLY,
    MATCH_TOURNAMENT,
    MATCH_TRAINING,
    Match,
    MatchPlayer,
    PointEvent,
)
from ultimate_bot.features.matches import service
from ultimate_bot.features.matches.importer import parse_workbook

CAP = "match-stats"
IMPORT = "Import dal foglio esistente"


def training_sheet(
    wb: Workbook, name: str, cells: dict[str, list[Any]], absent: tuple[str, ...] = ()
) -> None:
    """cells: player -> one value per point (codes or None); PRIORITÀ is 0 for `absent`."""
    ws = wb.create_sheet(name)
    points = max(len(v) for v in cells.values())
    ws.append(["PRESENTI", *range(1, points + 1), "M", "A", "PRIORITÀ"])
    for player, values in cells.items():
        padded = [*values, *[None] * (points - len(values))]
        ws.append([player, *padded, 0, 0, 0 if player in absent else 1])
    ws.append(["PULL"])
    ws.append(["HANG-TIME (s)"])


def match_sheet(
    wb: Workbook,
    name: str,
    lines: dict[str, list[tuple[bool, str | None]]],
    pulls: list[str | None] | None = None,
    hang: list[float | None] | None = None,
    finished: bool = True,
) -> None:
    """lines: player -> (on the line, codes) per point."""
    ws = wb.create_sheet(name)
    points = max(len(v) for v in lines.values())
    header: list[Any] = ["METE", "A/D", "N°/Soprannomi", "PRESENTI"]
    for n in range(1, points + 1):
        header += [n, None]
    ws.append(header)
    for player, values in lines.items():
        row: list[Any] = [0, "A", None, player]
        for on, codes in values:
            row += [on, codes]
        ws.append(row)
    if pulls is not None:
        ws.append(["PULL", None, None, None, *[x for p in pulls for x in (p, None)]])
        ws.append(
            ["HANG-TIME (s)", None, None, None, *[x for h in (hang or []) for x in (h, None)]]
        )
    ws.append(["ONE TRIBE"])
    ws.append([0])
    ws.append([0])
    ws.append([None])
    ws.append([finished])
    ws.append(["✅Fine Partita"])


def workbook() -> Workbook:
    wb = Workbook()
    wb.active.title = "Legenda"  # type: ignore[union-attr]
    wb.create_sheet("Stats")
    return wb


@covers(CAP, IMPORT, "Tipo dal nome del foglio")
def test_kind_from_sheet_name() -> None:
    wb = workbook()
    training_sheet(wb, "All_170726", {"Rossi Mario": ["M", None]})
    match_sheet(wb, "Amichevole_ItaliaU20", {"Rossi Mario": [(True, "A")]})
    match_sheet(wb, "SerieA_Padova", {"Rossi Mario": [(True, None)]})
    training_sheet(wb, "All_100726", {"Rossi Mario": ["D"]})
    result = parse_workbook(wb)
    by_key = {m.key: m for m in result.matches}
    training = by_key["All_170726"]
    assert (training.kind, training.date, len(training.points)) == (
        MATCH_TRAINING,
        date(2026, 7, 17),
        1,
    )
    assert training.points[0].events == (("Rossi Mario", "M"),)
    friendly = by_key["Amichevole_ItaliaU20"]
    assert (friendly.kind, friendly.opponent, friendly.tournament) == (
        MATCH_FRIENDLY,
        "ItaliaU20",
        None,
    )
    serie_a = by_key["SerieA_Padova"]
    assert (serie_a.kind, serie_a.tournament, serie_a.opponent) == (
        MATCH_TOURNAMENT,
        "SerieA",
        "Padova",
    )
    assert serie_a.points[0].on_line == ("Rossi Mario",) and serie_a.points[0].line is None
    assert result.warnings == []


@covers(CAP, "Data delle partite senza data nel nome", "Data stimata")
def test_estimated_date() -> None:
    wb = workbook()
    training_sheet(wb, "All_090626", {"Rossi Mario": ["M"]})
    match_sheet(wb, "SerieA_Padova", {"Rossi Mario": [(True, "M")]})
    training_sheet(wb, "All_040626", {"Rossi Mario": ["A"]})
    match_sheet(wb, "SerieA_Discobolo", {"Rossi Mario": [(True, None)]})  # nothing after it
    result = parse_workbook(wb)
    by_key = {m.key: m for m in result.matches}
    assert by_key["SerieA_Padova"].date == date(2026, 6, 4)
    assert by_key["SerieA_Discobolo"].date == date(2026, 6, 4)
    assert "SerieA_Padova (04/06/2026)" in result.estimated
    assert not any("All_" in e for e in result.estimated)


def test_match_layout_details() -> None:
    wb = workbook()
    match_sheet(
        wb,
        "SpringI_PUC(2)",
        {
            "Rossi Mario": [(True, "D, s,S"), (False, None), (False, None)],
            "Bianchi Luca (E)": [(True, "X"), (True, "M"), (False, None)],
        },
        pulls=["Rossi Mario", None, None],
        hang=[7.5, None, None],
        finished=False,
    )
    training_sheet(wb, "All_010426", {"Rossi Mario": [None]}, absent=("Rossi Mario",))  # empty
    result = parse_workbook(wb)
    [m] = result.matches
    assert m.opponent == "PUC" and not m.finished and len(m.points) == 2
    first, second = m.points
    assert first.line == LINE_DEFENSE and first.puller == "Rossi Mario" and first.hang_time == 7.5
    assert first.events == (("Rossi Mario", "D"), ("Rossi Mario", "S"), ("Rossi Mario", "S"))
    assert second.line == LINE_OFFENSE and second.on_line == ("Bianchi Luca (E)",)
    assert result.empty == ["All_010426"]
    assert result.warnings == ["SpringI_PUC(2): codice «X» sconosciuto, saltato"]


def test_unrecognised_sheet_is_reported() -> None:
    wb = workbook()
    wb.create_sheet("Appunti").append(["note"])
    assert parse_workbook(wb).warnings == ["Appunti: foglio non riconosciuto, saltato"]


async def _count(db: AsyncSession, model: type[Match] | type[PointEvent]) -> int:
    return (await db.execute(select(func.count()).select_from(model))).scalar_one()


@covers(CAP, IMPORT, "Import ripetuto")
async def test_import_twice(db: AsyncSession) -> None:
    await make_player(db, 1)
    wb = workbook()
    training_sheet(wb, "All_170726", {"Rossi Mario": ["M", "A"]})
    match_sheet(wb, "SerieA_Padova", {"Rossi Mario": [(True, "D")]})
    for _ in range(2):
        report = await service.replace_imported(db, parse_workbook(wb).matches)
    assert await _count(db, Match) == 2 and await _count(db, PointEvent) == 3
    assert report.imported == {MATCH_TRAINING: 1, MATCH_TOURNAMENT: 1}


@covers(CAP, "Nomi non riconosciuti nell'import", "Nome sconosciuto")
async def test_unknown_name(db: AsyncSession) -> None:
    await make_player(db, 1, "Luca", "Bianchi")
    wb = workbook()
    training_sheet(wb, "All_170726", {"Rossi Mario": ["M", "E,A"], "Bianchi Luca (E)": ["A", None]})
    report = await service.replace_imported(db, parse_workbook(wb).matches)
    assert report.unknown == {"Rossi Mario": 3}
    [stats] = await service.player_game_stats(db, date(2026, 1, 1), date(2026, 12, 31))
    assert stats.player.full_name == "Bianchi Luca" and stats.counts["A"] == 1


@covers(CAP, "Presenti nell'import", "Presenti di un allenamento")
async def test_training_present_players(db: AsyncSession) -> None:
    rossi = await make_player(db, 1)
    bianchi = await make_player(db, 2, "Luca", "Bianchi")
    await make_player(db, 3, "Giulia", "Verdi")
    wb = workbook()
    cells = {"Rossi Mario": ["M"], "Bianchi Luca": [None], "Verdi Giulia": [None]}
    training_sheet(wb, "All_170726", cells, absent=("Verdi Giulia",))
    [parsed] = parse_workbook(wb).matches
    assert parsed.present == ("Rossi Mario", "Bianchi Luca")
    await service.replace_imported(db, [parsed])
    rows = await db.execute(select(MatchPlayer.player_id).order_by(MatchPlayer.player_id))
    assert rows.scalars().all() == [rossi.id, bianchi.id]
