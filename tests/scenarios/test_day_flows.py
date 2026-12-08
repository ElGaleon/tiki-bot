"""Whole training days across features: poll, carpool, stats, lookup, admin corrections."""

from datetime import date

from tests.scenarios.world import ADMIN, GIULIA, LUCA, MARIO, World

THU = date(2026, 11, 26)


async def _morning(world: World) -> int:
    """Team set up, Thursday training 19:00-21:00, 07:00 poll and carpool, Mario drives Luca."""
    await world.setup_topics()
    for u in (MARIO, LUCA, GIULIA):
        await world.register(u)
    await world.add_recurring("gio 19:00-21:00 Parco Nord")
    await world.open_day(THU)
    sid = (await world.only_session(THU)).id
    world.at("2026-11-26 09:00")
    await world.present(MARIO, sid)
    await world.present(LUCA, sid)
    await world.offer_ride(MARIO, 3, "Piazza Roma", "18:15")
    await world.click(LUCA, "Mario", world.board())
    return sid


async def _leaderboard(world: World) -> str:
    await world.say(GIULIA, "/classifica")
    return world.last_private(GIULIA).text


async def test_normal_training_day(world: World) -> None:
    sid = await _morning(world)
    await world.absent(GIULIA, sid)
    await world.ping()  # everyone answered: no ping
    assert not any("Manca il vostro voto" in m.text for m in world.topic("campo"))
    await world.close_poll()
    await world.start_training(sid)

    board = world.board()
    assert board.buttons() == [] and "Bianchi Luca" in board.text and "18:15" in board.text
    world.at("2026-11-26 22:00")
    stats = await _leaderboard(world)
    assert "Rossi Mario – 1/1" in stats and "Bianchi Luca – 1/1" in stats
    assert "Verdi Giulia – 0/1" in stats


async def test_cancelled_with_poll_and_carpool_open(world: World) -> None:
    sid = await _morning(world)
    world.at("2026-11-26 11:00")
    await world.cancel_session("26/11")

    poll = next(m for m in world.topic("campo") if m.poll)
    assert poll.poll is not None and poll.poll["is_closed"]
    assert "annullato" in world.topic("campo")[-1].text.lower()
    board = world.board()
    assert "annullato" in board.text and board.buttons() == []
    assert "Rossi Mario" not in board.text  # offers deleted

    await world.present(GIULIA, sid)  # the poll is closed: ignored
    assert "Giulia" not in await world.presence(sid)
    world.at("2026-11-26 22:00")
    assert "Rossi Mario – 0/0" in await _leaderboard(world)  # cancelled: not counted
    await world.say(MARIO, "/allenamento oggi")
    assert "annullato" in world.last_private(MARIO).text
    await world.run_job(f"carpool-close-{sid}")
    assert world.board().buttons() == []


async def test_varied_with_poll_and_carpool_open(world: World) -> None:
    sid = await _morning(world)
    world.at("2026-11-26 11:00")
    await world.edit_session("26/11", "20:30-22:30 Sasso Marconi", place="44.4,11.26")

    notice = world.topic("campo")[-1].text
    assert "Variazione" in notice and "20:30–22:30" in notice and "Sasso Marconi" in notice
    board = world.board()
    assert "20:30–22:30" in board.text and "Bianchi Luca" in board.text  # rides kept
    world.at("2026-11-26 20:00")  # after the old start, before the new one: still open
    await world.click(GIULIA, "Mario", world.board())
    assert "Verdi Giulia" in world.board().text
    await world.start_training(sid)  # close job moved to 20:30
    assert world.board().buttons() == []
    await world.say(MARIO, "/allenamento oggi")
    reply = world.last_private(MARIO).text
    assert "20:30–22:30" in reply and "Sasso Marconi" in reply and "query=44.4,11.26" in reply


async def test_admin_corrections_attendance_carpool_and_gym(world: World) -> None:
    sid = await _morning(world)

    # Correction to absent while the carpool is open frees the seat.
    world.at("2026-11-26 11:00")
    await world.say(ADMIN, "/presenze")
    await world.click(ADMIN, "26/11", world.last_private(ADMIN))
    await world.click(ADMIN, "Luca", world.last_private(ADMIN))
    assert await world.presence(sid) == {"Mario": True, "Luca": False}
    assert "Bianchi Luca" not in world.board().text
    await world.present(LUCA, sid)  # a later vote does not beat the admin
    assert (await world.presence(sid))["Luca"] is False

    # After the poll closed, the admin marks Giulia present: the leaderboard follows.
    await world.close_poll()
    world.at("2026-11-26 21:30")
    await world.say(ADMIN, "/presenze")
    await world.click(ADMIN, "26/11", world.last_private(ADMIN))
    await world.click(ADMIN, "Giulia", world.last_private(ADMIN))
    stats = await _leaderboard(world)
    assert "Verdi Giulia – 1/1" in stats and "Bianchi Luca – 0/1" in stats

    # Gym: a photo, then the admin adds a forgotten day and removes the photo day.
    world.at("2026-11-26 18:00")
    await world.photo(GIULIA)
    await world.say(ADMIN, "/palestra_correggi")
    await world.click(ADMIN, "Giulia", world.last_private(ADMIN))
    picker = world.last_private(ADMIN)
    await world.click(ADMIN, "· 25/11", picker)
    await world.click(ADMIN, "✅ 26/11", world.last_private(ADMIN))
    assert await world.gym_days(GIULIA) == [date(2026, 11, 25)]
