"""Read the team's stats spreadsheet (Google Sheets export, .xlsx) into parsed matches.

Two sheet layouts, both with one column per point (header row = point numbers):
- training `All_<ddmmyy>`: A = player name, point cell = codes ("E,A");
- match `<Torneo>_<Avversario>` / `Amichevole_<Avversario>`: D = player name, each point
  is a pair of columns (on the line TRUE/FALSE, codes).
Rows labelled `PULL` (puller name) and `HANG-TIME (s)` (seconds) follow the players.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from openpyxl.workbook.workbook import Workbook

from ultimate_bot.config import EVENT_WEIGHTS
from ultimate_bot.core.timeutil import fmt_date
from ultimate_bot.db.models import (
    LINE_DEFENSE,
    LINE_OFFENSE,
    MATCH_FRIENDLY,
    MATCH_TOURNAMENT,
    MATCH_TRAINING,
)
from ultimate_bot.features.matches.service import ParsedMatch, ParsedPoint

SKIPPED_SHEETS = {"legenda", "stats", "roster"}
FRIENDLY_PREFIX = "amichevole"
TRAINING_NAME = re.compile(r"^All_(\d{2})(\d{2})(\d{2})$")
PULL, HANG_TIME, FOOTER = "PULL", "HANG-TIME (s)", "ONE TRIBE"
# Training sheets: SUBTOTAL(103, A) per row, 1 when the row is shown, i.e. the player came.
PRESENT_COLUMN = "PRIORITÀ"
LINE_COLUMN = 1  # match sheets: A/D set for the players called up
FINISHED_LABEL = "Fine Partita"

Row = Sequence[Any]


@dataclass
class ParseResult:
    matches: list[ParsedMatch] = field(default_factory=list)
    estimated: list[str] = field(default_factory=list)  # sheet names with an estimated date
    empty: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Sheet:
    name: str
    kind: str
    day: date | None
    tournament: str | None
    opponent: str | None
    rows: list[Row]


def _cell(row: Row, col: int) -> Any:
    return row[col] if col < len(row) else None


def _label(row: Row) -> str:
    value = _cell(row, 0)
    return value.strip() if isinstance(value, str) else ""


def _name(value: Any) -> str | None:
    return value.strip() or None if isinstance(value, str) else None


def _seconds(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value) if value > 0 else None
    if isinstance(value, str):
        try:
            seconds = float(value.strip().rstrip("s").replace(",", "."))
        except ValueError:
            return None
        return seconds if seconds > 0 else None
    return None


def _codes(value: Any, sheet: str, warnings: list[str]) -> list[str]:
    if not isinstance(value, str):
        return []
    codes = [c.strip().upper() for c in value.split(",") if c.strip()]
    for code in codes:
        if code not in EVENT_WEIGHTS:
            warnings.append(f"{sheet}: codice «{code}» sconosciuto, saltato")
    return [c for c in codes if c in EVENT_WEIGHTS]


def _point_columns(header: Row, first: int) -> list[int]:
    """Columns whose header is a point number, from `first` on."""
    return [
        c
        for c in range(first, len(header))
        if isinstance(header[c], int | float) and not isinstance(header[c], bool)
    ]


def _labelled(rows: list[Row], label: str) -> Row | None:
    return next((r for r in rows if _label(r) == label), None)


def _player_rows(rows: list[Row]) -> list[Row]:
    """Rows between the header and the first labelled footer row."""
    out: list[Row] = []
    for row in rows[1:]:
        if _label(row) in (PULL, HANG_TIME, FOOTER) or FINISHED_LABEL in _label(row):
            break
        out.append(row)
    return out


def _finished(rows: list[Row]) -> bool:
    for i, row in enumerate(rows):
        if FINISHED_LABEL in _label(row):
            above = [_cell(r, 0) for r in rows[max(0, i - 2) : i]]
            return any(v is True for v in above)
    return True  # trainings have no flag: they are complete


def _full_opponent(rows: list[Row]) -> str | None:
    """The opponent's full name, written three rows under the "ONE TRIBE" label."""
    for i, row in enumerate(rows):
        if _label(row) == FOOTER and i + 3 < len(rows):
            return _name(_cell(rows[i + 3], 0))
    return None


def _present(sheet: _Sheet) -> tuple[str, ...]:
    """Players at the match: PRIORITÀ = 1 in trainings, a line assigned in matches."""
    players = _player_rows(sheet.rows)
    if sheet.kind == MATCH_TRAINING:
        header = list(sheet.rows[0])
        if PRESENT_COLUMN not in header:
            return ()
        col = header.index(PRESENT_COLUMN)
        chosen = [r for r in players if _cell(r, col) == 1]
        name_col = 0
    else:
        chosen = [r for r in players if _name(_cell(r, LINE_COLUMN))]
        name_col = 3
    return tuple(n for r in chosen if (n := _name(_cell(r, name_col))))


def _points(sheet: _Sheet, warnings: list[str]) -> list[ParsedPoint]:
    rows = sheet.rows
    training = sheet.kind == MATCH_TRAINING
    name_col, step = (0, 0) if training else (3, 1)  # match: codes one column right
    pull_row, hang_row = _labelled(rows, PULL), _labelled(rows, HANG_TIME)
    players = [(r, _name(_cell(r, name_col))) for r in _player_rows(rows)]
    points: list[ParsedPoint] = []
    for col in _point_columns(rows[0], 1 if training else 4):
        on_line = tuple(n for r, n in players if n and not training and _cell(r, col) is True)
        events = tuple(
            (n, code)
            for r, n in players
            if n
            for code in _codes(_cell(r, col + step), sheet.name, warnings)
        )
        puller = _name(_cell(pull_row, col)) if pull_row else None
        hang = _seconds(_cell(hang_row, col)) if hang_row else None
        if not (on_line or events or puller or hang):
            continue
        line = None if training or pull_row is None else LINE_DEFENSE if puller else LINE_OFFENSE
        points.append(ParsedPoint(line, on_line, events, puller, hang))
    return points


def _classify(name: str, rows: list[Row]) -> _Sheet | None:
    if m := TRAINING_NAME.match(name):
        dd, mm, yy = (int(g) for g in m.groups())
        try:
            day = date(2000 + yy, mm, dd)
        except ValueError:
            return None
        return _Sheet(name, MATCH_TRAINING, day, None, None, rows)
    prefix, sep, suffix = name.partition("_")
    if not sep or not suffix:
        return None
    opponent = _full_opponent(rows) or re.sub(r"\s*\(\d+\)$", "", suffix).strip()
    if prefix.casefold() == FRIENDLY_PREFIX:
        return _Sheet(name, MATCH_FRIENDLY, None, None, opponent, rows)
    return _Sheet(name, MATCH_TOURNAMENT, None, prefix, opponent, rows)


def _estimate_dates(sheets: list[_Sheet]) -> dict[str, date]:
    """Undated sheet -> date of the next training sheet in the file (the closest earlier
    training, since sheets go newest first); with none after it, the last one before it."""
    out: dict[str, date] = {}
    for i, s in enumerate(sheets):
        if s.day is not None:
            continue
        after = next((t.day for t in sheets[i + 1 :] if t.day is not None), None)
        before = next((t.day for t in reversed(sheets[:i]) if t.day is not None), None)
        if (day := after or before) is not None:
            out[s.name] = day
    return out


def parse_workbook(wb: Workbook) -> ParseResult:
    result = ParseResult()
    sheets: list[_Sheet] = []
    for ws in wb.worksheets:
        if ws.title.casefold() in SKIPPED_SHEETS:
            continue
        rows: list[Row] = [tuple(r) for r in ws.iter_rows(values_only=True)]
        header = _cell(rows[0], 0) if rows else None
        sheet = _classify(ws.title, rows) if rows else None
        expected = "PRESENTI" if sheet and sheet.kind == MATCH_TRAINING else "METE"
        if sheet is None or header != expected:
            result.warnings.append(f"{ws.title}: foglio non riconosciuto, saltato")
            continue
        sheets.append(sheet)

    estimated = _estimate_dates(sheets)
    for sheet in sheets:
        day = sheet.day or estimated.get(sheet.name)
        if day is None:
            result.warnings.append(f"{sheet.name}: data non ricavabile, saltato")
            continue
        points = _points(sheet, result.warnings)
        present = _present(sheet)
        if not points and not present:
            result.empty.append(sheet.name)
            continue
        if sheet.day is None:
            result.estimated.append(f"{sheet.name} ({fmt_date(day)})")
        result.matches.append(
            ParsedMatch(
                key=sheet.name,
                kind=sheet.kind,
                date=day,
                tournament=sheet.tournament,
                opponent=sheet.opponent,
                finished=_finished(sheet.rows),
                present=present,
                points=tuple(points),
            )
        )
    return result
