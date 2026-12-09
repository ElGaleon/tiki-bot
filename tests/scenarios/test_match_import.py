"""/importa_partite: an admin sends the stats spreadsheet to the bot in private."""

from io import BytesIO

from openpyxl import Workbook

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, LUCA, MARIO, World
from tests.test_match_import import training_sheet, workbook

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def xlsx(wb: Workbook) -> bytes:
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


@covers("match-stats", "Nomi non riconosciuti nell'import", "Nome sconosciuto")
async def test_admin_imports_spreadsheet(world: World) -> None:
    await world.register(MARIO)
    wb = workbook()
    training_sheet(wb, "All_170726", {"Rossi Mario": ["M", "A"], "Bianchi Luca": ["E", None]})
    await world.say(ADMIN, "/importa_partite")
    assert ".xlsx" in world.last_private(ADMIN).text
    await world.document(ADMIN, "Stats.xlsx", XLSX, xlsx(wb))
    reply = world.last_private(ADMIN).text
    assert "Import completato" in reply and "Allenamento: 1" in reply
    assert "Bianchi Luca (1 eventi)" in reply


async def test_import_rejects_other_files_and_players(world: World) -> None:
    await world.say(ADMIN, "/importa_partite")
    await world.document(ADMIN, "scheda.pdf", "application/pdf", b"%PDF")
    assert "non valido" in world.last_private(ADMIN).text
    await world.document(ADMIN, "rotto.xlsx", XLSX, b"not a zip")
    assert "non valido" in world.last_private(ADMIN).text
    await world.say(LUCA, "/importa_partite")
    assert "riservato" in world.last_private(LUCA).text
