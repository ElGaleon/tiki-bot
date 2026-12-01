from datetime import date, time

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, GIULIA, LUCA, MARIO, User, World
from ultimate_bot.db.models import SESSION_CANCELLED, EquipmentDuty, TrainingSession

PLAN = "gym-plan"
DUTY = "equipment-duty"
THU = date(2026, 11, 26)
PDF = "application/pdf"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SARA = User(6, "Sara", "Neri")
PAOLO = User(7, "Paolo", "Gialli")
FIVE = (MARIO, LUCA, GIULIA, SARA, PAOLO)


async def _upload(world: World, file_name: str, mime: str) -> None:
    await world.say(ADMIN, "/scheda_aggiungi")
    await world.document(ADMIN, file_name, mime)


@covers(PLAN, "Caricamento della scheda palestra", "Admin carica un PDF")
async def test_admin_uploads_pdf(world: World) -> None:
    await _upload(world, "scheda.pdf", PDF)
    assert "Scheda aggiornata" in world.last_private(ADMIN).text
    await world.say(MARIO, "/scheda")
    assert world.last_private(MARIO).document == "id:scheda.pdf"


@covers(PLAN, "Caricamento della scheda palestra", "Formato non valido")
async def test_wrong_format_is_refused(world: World) -> None:
    await _upload(world, "foto.jpg", "image/jpeg")
    assert "PDF o XLSX" in world.last_private(ADMIN).text
    await world.document(ADMIN, "scheda.xlsx", XLSX)  # still waiting for the file
    assert "Scheda aggiornata" in world.last_private(ADMIN).text


@covers(PLAN, "Caricamento della scheda palestra", "Non admin")
async def test_non_admin_cannot_upload(world: World) -> None:
    await world.say(MARIO, "/scheda_aggiungi")
    assert "riservato" in world.last_private(MARIO).text
    await world.document(MARIO, "scheda.pdf", PDF)
    await world.say(MARIO, "/scheda")
    assert "Non c'è ancora" in world.last_private(MARIO).text


@covers(PLAN, "Consultazione della scheda palestra", "Scheda aggiornata")
async def test_newest_plan_wins_in_group_topic(world: World) -> None:
    await world.setup_topics()
    await _upload(world, "vecchia.pdf", PDF)
    await _upload(world, "nuova.xlsx", XLSX)
    await world.say(MARIO, "/scheda", chat="group", thread="palestra")
    assert world.topic("palestra")[-1].document == "id:nuova.xlsx"


@covers(PLAN, "Consultazione della scheda palestra", "Nessuna scheda")
async def test_no_plan_yet(world: World) -> None:
    await world.say(MARIO, "/scheda")
    assert "Non c'è ancora una scheda" in world.last_private(MARIO).text


async def _day(world: World, day: date = THU, *present: User) -> int:
    await world.open_day(day)
    sid = (await world.only_session(day)).id
    for u in present:
        await world.present(u, sid)
    return sid


def _duty_messages(world: World) -> list[str]:
    return [m.text for m in world.topic("campo") if "Responsabili materiale" in m.text]


def _mentioned(text: str, *users: User) -> bool:
    return all(f"tg://user?id={u.id}" in text for u in users)


async def _setup(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Parco Nord")


@covers(DUTY, "Scelta dei responsabili materiale", "Pochi presenti")
async def test_all_present_when_fewer_than_four(world: World) -> None:
    await _setup(world)
    sid = await _day(world, THU, MARIO, LUCA, GIULIA)
    await world.close_poll()
    (text,) = _duty_messages(world)
    assert _mentioned(text, MARIO, LUCA, GIULIA)
    poll = (await world.session(sid)).poll_message_id
    assert world.topic("campo")[-1].reply_to == poll


@covers(DUTY, "Scelta dei responsabili materiale", "Meno presenti al campo")
async def test_most_present_player_is_spared(world: World) -> None:
    await _setup(world)
    await _day(world, THU, LUCA)  # Luca has one more presence in the window
    await world.close_poll()
    await _day(world, date(2026, 12, 3), *FIVE)
    await world.close_poll()
    text = _duty_messages(world)[-1]
    assert _mentioned(text, MARIO, GIULIA, SARA, PAOLO)
    assert f"tg://user?id={LUCA.id}" not in text


@covers(DUTY, "Scelta dei responsabili materiale", "Precedenza a chi ha fatto meno turni")
async def test_fewest_duties_first(world: World) -> None:
    await _setup(world)
    await _day(world, THU, *FIVE)
    async with world.db.begin() as db:  # past duties on old cancelled trainings
        old = [
            TrainingSession(
                date=date(2026, 1, d),
                start_time=time(20),
                location_name="x",
                status=SESSION_CANCELLED,
            )
            for d in (1, 2)
        ]
        db.add_all(old)
        await db.flush()
        luca, giulia = await world.player(LUCA), await world.player(GIULIA)
        assert luca is not None and giulia is not None
        db.add_all(
            [
                EquipmentDuty(session_id=old[0].id, player_id=luca.id),
                EquipmentDuty(session_id=old[0].id, player_id=giulia.id),
                EquipmentDuty(session_id=old[1].id, player_id=giulia.id),
            ]
        )
    await world.close_poll()
    (text,) = _duty_messages(world)
    assert _mentioned(text, MARIO, SARA, PAOLO, LUCA)
    assert f"tg://user?id={GIULIA.id}" not in text


@covers(DUTY, "Scelta dei responsabili materiale", "Nessun presente")
async def test_nobody_present_no_message(world: World) -> None:
    await _setup(world)
    await _day(world, THU)
    await world.close_poll()
    assert _duty_messages(world) == []


@covers(DUTY, "Scelta dei responsabili materiale", "Riavvio dopo la chiusura")
async def test_restart_does_not_pick_again(world: World) -> None:
    await _setup(world)
    await _day(world, THU, *FIVE)
    await world.close_poll()
    world.at("2026-11-26 16:00")
    await world.restart()
    assert len(_duty_messages(world)) == 1
