from datetime import date

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, GIULIA, LUCA, MARIO, World

GYM = "gym-attendance"
STATS = "attendance-stats"


async def _photo_on(world: World, day: date, user: object = MARIO, **kw: object) -> int:
    world.at(f"{day:%Y-%m-%d} 18:00")
    return await world.photo(user, **kw)  # type: ignore[arg-type]


@covers(GYM, "Check-in da foto", "Prima foto del giorno", "Seconda foto nello stesso giorno")
async def test_photo_checkin_once_per_day(world: World) -> None:
    await world.setup_topics()
    first = await _photo_on(world, date(2026, 11, 26))
    await world.photo(MARIO)
    assert await world.gym_days(MARIO) == [date(2026, 11, 26)]
    (reaction,) = world.tg.calls_of("setMessageReaction")
    assert reaction.params["message_id"] == first
    assert reaction.params["reaction"][0]["emoji"] == "🔥"


@covers(GYM, "Check-in da foto", "Foto in un altro topic", "Foto inoltrata")
async def test_photo_elsewhere_or_forwarded(world: World) -> None:
    await world.setup_topics()
    await world.photo(MARIO, thread="generale")
    await world.photo(MARIO, forwarded=True)
    assert await world.gym_days(MARIO) == []
    assert world.tg.calls_of("setMessageReaction") == []


@covers(
    GYM,
    "Percentuale obiettivo settimanale",
    "Settimana sopra obiettivo",
    "Nessuna settimana terminata",
)
async def test_weekly_target(world: World) -> None:
    await world.setup_topics()
    world.at("2026-11-16 08:00")
    await world.register(MARIO)
    for d in (16, 17, 18, 24):  # 3 in the first week, 1 in the second
        await _photo_on(world, date(2026, 11, d))
    world.at("2026-12-01 10:00")
    await world.say(MARIO, "/stats 16/11/2026 29/11/2026")
    assert "Mario Rossi – 4 (obiettivo 75%)" in world.last_private(MARIO).text
    await world.say(MARIO, "/stats 30/11/2026 01/12/2026")
    assert "(obiettivo n/d)" in world.last_private(MARIO).text


@covers(GYM, "Correzione palestra da admin", "Foto cancellata")
async def test_admin_removes_gym_day(world: World) -> None:
    await world.setup_topics()
    world.at("2026-11-19 08:00")
    await world.register(MARIO)
    await _photo_on(world, date(2026, 11, 20))
    world.at("2026-11-26 10:00")
    await world.say(ADMIN, "/palestra_correggi")
    await world.click(ADMIN, "Mario", world.last_private(ADMIN))
    await world.click(ADMIN, "✅ 20/11", world.last_private(ADMIN))
    assert await world.gym_days(MARIO) == []
    await world.say(MARIO, "/classifica")
    assert "Mario Rossi – 0 " in world.last_private(MARIO).text
    await world.click(ADMIN, "· 21/11", world.last_private(ADMIN))  # admins can also add
    assert await world.gym_days(MARIO) == [date(2026, 11, 21)]


# --- statistics -------------------------------------------------------------------


async def _trainings(world: World, days: list[date], present: list[object]) -> None:
    for d in days:
        await world.add_extra(f"{d:%d/%m/%Y} 20:00-22:00 Parco Nord")
    for d in days:
        await world.open_day(d)
        training = await world.only_session(d)
        if training.poll_id is None:
            continue  # cancelled
        for u in present:
            await world.present(u, training.id)  # type: ignore[arg-type]
        await world.close_poll()


@covers(STATS, "Classifica del mese corrente", "Classifica a metà mese")
async def test_leaderboard_mid_month(world: World) -> None:
    await world.setup_topics()
    await world.register(MARIO)
    await world.register(LUCA)
    await _trainings(world, [date(2026, 11, 30), date(2026, 12, 2), date(2026, 12, 9)], [MARIO])
    await _photo_on(world, date(2026, 12, 3), LUCA)
    world.at("2026-12-15 12:00")
    await world.say(LUCA, "/classifica", chat="group", thread="generale")
    text = world.topic("generale")[-1].text
    assert "01/12/2026 – 15/12/2026" in text
    assert "Mario Rossi – 2/2" in text  # 30/11 is last month
    assert "Luca Bianchi – 1 " in text


@covers(STATS, "Statistiche per intervallo", "Intervallo valido", "Intervallo invertito")
@covers(STATS, "Percentuale campo", "Allenamento annullato")
async def test_range_stats_and_cancelled_training(world: World) -> None:
    await world.setup_topics()
    await world.register(MARIO)
    days = [date(2026, 12, d) for d in range(1, 9)]
    for d in days:
        await world.add_extra(f"{d:%d/%m/%Y} 20:00-22:00 Parco Nord")
    await world.cancel_session("05/12")
    for d in days:
        await world.open_day(d)
        training = await world.only_session(d)
        if training.poll_id is not None:
            await world.present(MARIO, training.id)
            await world.close_poll()
    world.at("2026-12-20 10:00")
    await world.say(MARIO, "/stats 01/09/2026 30/11/2026")
    assert "01/09/2026 – 30/11/2026" in world.last_private(MARIO).text
    await world.say(MARIO, "/stats 01/12/2026 08/12/2026")
    assert "Mario Rossi – 7/7 (100%)" in world.last_private(MARIO).text
    await world.say(MARIO, "/stats 30/11/2026 01/09/2026")
    assert "GG/MM/AAAA" in world.last_private(MARIO).text


@covers(STATS, "Riepilogo mensile con premiazione", "Pari merito", "Mese senza presenze")
async def test_monthly_summary_tie_and_no_gym(world: World) -> None:
    await world.setup_topics()
    for u in (MARIO, LUCA, GIULIA):
        await world.register(u)
    days = [date(2026, 12, d) for d in range(1, 10)]
    await _trainings(world, days, [MARIO, LUCA])
    await world.present(GIULIA, (await world.only_session(days[-1])).id)  # after close: ignored
    world.at("2027-01-01 09:00")
    await world.run_job("monthly_summary")
    summary = world.topic("generale")[-1].text
    assert "Premiazione di dicembre" in summary
    campo = next(line for line in summary.splitlines() if line.startswith("Campo:"))
    assert f"tg://user?id={MARIO.id}" in campo and f"tg://user?id={LUCA.id}" in campo
    assert f"tg://user?id={GIULIA.id}" not in campo
    assert "9" in campo
    assert "Palestra: nessun vincitore" in summary
