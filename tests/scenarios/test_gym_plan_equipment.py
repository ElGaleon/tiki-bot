from datetime import date, time

from sqlalchemy import select

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, GIULIA, LUCA, MARIO, User, World
from ultimate_bot.db.models import SESSION_CANCELLED, EquipmentDuty, TrainingSession
from ultimate_bot.features.field_attendance import service as attendance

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


@covers(DUTY, "Scelta dei responsabili materiale", "Staff presente")
async def test_staff_is_never_on_duty(world: World) -> None:
    await _setup(world)
    await world.register(GIULIA, staff=True)
    await _day(world, THU, MARIO, LUCA, GIULIA)
    await world.close_poll()
    world.at("2026-11-26 23:00")
    await world.say(ADMIN, "/responsabili")  # the recompute skips staff too
    for text in _duty_messages(world):
        assert _mentioned(text, MARIO, LUCA) and f"tg://user?id={GIULIA.id}" not in text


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


RECOMPUTE = "Ricalcolo dei responsabili materiale"


async def _correct(world: World, sid: int, *users: User) -> None:
    """Admin flips the presence of `users` on session `sid`."""
    async with world.db.begin() as db:
        for u in users:
            player = await world.player(u)
            assert player is not None
            await attendance.toggle_admin(db, sid, player.id, ADMIN.id)


async def _duty_ids(world: World, sid: int) -> set[int]:
    async with world.db() as db:
        rows = await db.execute(
            select(EquipmentDuty.player_id).where(EquipmentDuty.session_id == sid)
        )
        return set(rows.scalars())


@covers(DUTY, RECOMPUTE, "Ricalcolo dopo le correzioni")
async def test_recompute_uses_corrected_attendance(world: World) -> None:
    await _setup(world)
    await world.register(GIULIA)
    sid = await _day(world, THU, MARIO, LUCA)
    await world.close_poll()
    await _correct(world, sid, MARIO, LUCA, GIULIA)  # Mario, Luca absent; Giulia present
    world.at("2026-11-26 23:00")
    await world.say(ADMIN, "/responsabili")
    reply = world.last_private(ADMIN).text
    assert "aggiornati" in reply and _mentioned(reply, GIULIA)
    assert f"tg://user?id={MARIO.id}" not in reply
    giulia = await world.player(GIULIA)
    assert giulia is not None and await _duty_ids(world, sid) == {giulia.id}
    texts = _duty_messages(world)
    assert len(texts) == 2 and texts[-1] == reply
    poll = (await world.session(sid)).poll_message_id
    assert world.topic("campo")[-1].reply_to == poll


@covers(DUTY, RECOMPUTE, "Nessun presente al ricalcolo")
async def test_recompute_without_presents_clears_duty(world: World) -> None:
    await _setup(world)
    sid = await _day(world, THU, MARIO)
    await world.close_poll()
    await _correct(world, sid, MARIO)
    await world.say(ADMIN, "/responsabili")
    assert "Nessun presente" in world.last_private(ADMIN).text
    assert await _duty_ids(world, sid) == set()
    assert len(_duty_messages(world)) == 1


@covers(DUTY, RECOMPUTE, "Non admin")
async def test_recompute_needs_admin(world: World) -> None:
    await _setup(world)
    sid = await _day(world, THU, MARIO)
    await world.close_poll()
    before = await _duty_ids(world, sid)
    await world.say(MARIO, "/responsabili")
    assert "Responsabili" not in world.last_private(MARIO).text
    assert await _duty_ids(world, sid) == before and len(_duty_messages(world)) == 1
