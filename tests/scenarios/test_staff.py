"""Coach and staff: registration step, out of attendance stats, poll results before closing."""

from datetime import date

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, GIULIA, LUCA, MARIO, World

ROSTER = "team-roster"
FIELD = "field-attendance"
STATS = "attendance-stats"
THU = date(2026, 11, 26)
RESULTS = "Risultati del sondaggio per lo staff"
EXCLUDED = "Staff escluso dalle presenze"


async def _day(world: World) -> int:
    await world.setup_topics()
    await world.register(MARIO)
    await world.register(LUCA)
    await world.register(GIULIA, staff=True)  # Giulia is the coach
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(THU)
    return (await world.only_session(THU)).id


@covers(ROSTER, "Registrazione in chat privata", "Registrazione del coach")
async def test_coach_registers_as_staff(world: World) -> None:
    await world.register(GIULIA, staff=True)
    player = await world.player(GIULIA)
    assert player is not None and player.staff
    assert "(staff)" in world.last_private(GIULIA).text


@covers(ROSTER, "Registrazione in chat privata", "Testo al posto del pulsante")
async def test_text_instead_of_staff_button(world: World) -> None:
    await world.say(MARIO, "/registrami")
    for answer in ("Mario", "Rossi", "15/03/1998", "no"):
        await world.say(MARIO, answer)
    assert "Usa i pulsanti" in world.last_private(MARIO).text
    assert await world.player(MARIO) is None
    await world.click(MARIO, "No", world.last_private(MARIO))
    player = await world.player(MARIO)
    assert player is not None and player.registered and not player.staff


@covers(ROSTER, EXCLUDED, "Staff con presenze", "Staff torna giocatore")
@covers(ROSTER, "Modifica dati giocatore da parte degli admin", "Admin segna un membro dello staff")
@covers(FIELD, "Voto dello staff", "Coach presente")
async def test_staff_out_of_leaderboard_until_unflagged(world: World) -> None:
    sid = await _day(world)
    await world.present(GIULIA, sid)
    await world.present(MARIO, sid)
    await world.close_poll()

    await world.say(MARIO, "/classifica")
    board = world.last_private(MARIO).text
    assert "Rossi Mario – 1/1" in board and "Giulia" not in board

    await world.say(ADMIN, "/giocatori")
    await world.click(ADMIN, "Giulia", world.last_private(ADMIN))
    await world.click(ADMIN, "Staff: sì", world.last_private(ADMIN))
    assert "Staff: no" in world.last_private(ADMIN).text
    await world.say(MARIO, "/classifica")
    assert "Verdi Giulia – 1/1" in world.last_private(MARIO).text

    await world.click(ADMIN, "Staff: no", world.last_private(ADMIN))
    await world.say(MARIO, "/classifica")
    assert "Giulia" not in world.last_private(MARIO).text


@covers(STATS, "Staff escluso dalle statistiche", "Coach con più presenze di tutti")
async def test_monthly_award_skips_staff(world: World) -> None:
    sid = await _day(world)
    await world.present(GIULIA, sid)
    await world.present(MARIO, sid)
    await world.close_poll()
    world.at("2026-12-01 09:00")
    await world.run_job("monthly_summary")
    summary = world.topic("generale")[-1].text
    award = summary.split("Premiazione")[1]
    assert "Mario" in award and "Giulia" not in summary


@covers(FIELD, "Ping ai non votanti alle 13:00", "Staff che non ha votato")
async def test_no_ping_for_staff(world: World) -> None:
    sid = await _day(world)
    await world.present(MARIO, sid)
    await world.absent(LUCA, sid)
    sent = len(world.topic("campo"))
    await world.ping()
    assert len(world.topic("campo")) == sent


@covers(FIELD, RESULTS, "Coach prima della chiusura", "Membro dello staff non admin", "Giocatore")
async def test_poll_results_for_staff_only(world: World) -> None:
    sid = await _day(world)
    await world.present(MARIO, sid)
    await world.present(GIULIA, sid)
    world.at("2026-11-26 11:00")

    await world.say(ADMIN, "/sondaggio")  # admin, not even registered
    text = world.last_private(ADMIN).text
    assert "📊 <b>Sondaggio gio 26/11/2026</b>\n🕗 20:00–22:00\n📍" in text
    assert "✅ Presenti (2): Rossi Mario, Verdi Giulia" in text
    assert "❌ Assenti (0): —" in text
    assert "⏳ Non votanti (1): Bianchi Luca" in text

    await world.say(GIULIA, "/sondaggio")  # staff, not admin
    assert "✅ Presenti (2)" in world.last_private(GIULIA).text

    await world.say(MARIO, "/sondaggio")
    assert "riservato" in world.last_private(MARIO).text


@covers(FIELD, RESULTS, "Nessun sondaggio aperto")
async def test_poll_results_after_close(world: World) -> None:
    await _day(world)
    await world.close_poll()
    world.at("2026-11-26 16:00")
    await world.say(GIULIA, "/sondaggio")
    assert world.last_private(GIULIA).text == "Nessun sondaggio aperto."
