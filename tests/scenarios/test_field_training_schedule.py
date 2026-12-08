from datetime import date, time

import httpx

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, MARIO, World
from ultimate_bot.db.models import SESSION_CANCELLED, TrainingSession

CAP = "field-training-schedule"
THU, TUE1, TUE2 = date(2026, 11, 26), date(2026, 12, 1), date(2026, 12, 8)


async def _planned(world: World) -> list[tuple[date, time, time | None, str]]:
    from sqlalchemy import select

    async with world.db() as db:
        rows = await db.execute(
            select(TrainingSession)
            .where(TrainingSession.status != SESSION_CANCELLED)
            .order_by(TrainingSession.date, TrainingSession.start_time)
        )
        return [(s.date, s.start_time, s.end_time, s.location_name) for s in rows.scalars()]


async def _coords(world: World, day: date) -> tuple[float | None, float | None]:
    s = await world.only_session(day)
    return s.lat, s.lon


# --- recurring, single changes, extras, cancellation --------------------------------------


@covers(CAP, "Allenamenti ricorrenti", "Creazione ricorrenza")
@covers(CAP, "Orario di fine obbligatorio", "Ricorrenza con intervallo")
async def test_create_recurring(world: World) -> None:
    await world.add_recurring("mar 20:00-22:00 Parco Nord")
    assert await _planned(world) == [
        (TUE1, time(20), time(22), "Parco Nord"),
        (TUE2, time(20), time(22), "Parco Nord"),
    ]
    assert "20:00–22:00" in world.last_private(ADMIN).text


@covers(CAP, "Allenamenti ricorrenti", "Disattivazione ricorrenza")
async def test_deactivate_recurring(world: World) -> None:
    await world.add_recurring("mar 20:00-22:00 Parco Nord")
    await world.say(ADMIN, "/ricorrenti")
    await world.click(ADMIN, "🗑", world.last_private(ADMIN))
    assert await _planned(world) == []
    await world.materialize(date(2026, 11, 27))
    assert await _planned(world) == []


@covers(CAP, "Variazione di un singolo allenamento", "Spostamento di orario")
@covers(CAP, "Orario di fine obbligatorio", "Modifica di un singolo allenamento")
async def test_move_single_session(world: World) -> None:
    await world.add_recurring("mar 20:00-22:00 Parco Nord")
    await world.edit_session("01/12", "21:00-23:00 Palazzetto", place="45.6,9.3")
    assert await _planned(world) == [
        (TUE1, time(21), time(23), "Palazzetto"),
        (TUE2, time(20), time(22), "Parco Nord"),
    ]


@covers(CAP, "Fine seguita dalle sessioni della ricorrenza", "Ricorrenza modificata")
async def test_recurring_edit_propagates_end_but_not_to_modified(world: World) -> None:
    await world.add_recurring("mar 20:00-22:00 Parco Nord")
    await world.edit_session("01/12", "21:00-23:00")
    await world.say(ADMIN, "/ricorrenti")
    await world.click(ADMIN, "✏️", world.last_private(ADMIN))
    await world.say(ADMIN, "mar 20:00-22:30 Parco Nord")
    await world.say(ADMIN, "45.5,9.2")
    assert await _planned(world) == [
        (TUE1, time(21), time(23), "Parco Nord"),  # changed by hand: kept
        (TUE2, time(20), time(22, 30), "Parco Nord"),
    ]


@covers(CAP, "Allenamento extra", "Extra creato in giornata")
async def test_same_day_extra_sends_poll_now(world: World) -> None:
    await world.setup_topics()
    world.at("2026-11-26 10:00")
    await world.add_extra("26/11/2026 19:00-21:00 Parco Nord")
    (poll,) = world.tg.calls_of("sendPoll")
    assert "19:00–21:00" in poll.params["question"]


@covers(CAP, "Orario di fine obbligatorio", "Extra con intervallo")
async def test_extra_with_range(world: World) -> None:
    await world.add_extra("28/11/2026 20:00-22:00 Parco Nord")
    assert await _planned(world) == [(date(2026, 11, 28), time(20), time(22), "Parco Nord")]


@covers(CAP, "Orario di fine obbligatorio", "Fine mancante", "Fine prima dell'inizio")
async def test_range_errors_ask_again(world: World) -> None:
    await world.say(ADMIN, "/ricorrenti")
    await world.click(ADMIN, "Aggiungi", world.last_private(ADMIN))
    await world.say(ADMIN, "mar 20:00 Parco Nord")
    assert "mar 20:00-22:00 Parco Nord" in world.last_private(ADMIN).text
    await world.say(ADMIN, "mar 22:00-20:00 Parco Nord")
    assert "dopo l'inizio" in world.last_private(ADMIN).text
    await world.say(ADMIN, "mar 20:00-22:00 Parco Nord")  # same step, now accepted
    await world.say(ADMIN, "-")
    assert len(await _planned(world)) == 2


@covers(CAP, "Annullamento", "Annullamento prima dell'apertura del sondaggio")
async def test_cancel_before_poll(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("ven 20:00-22:00 Parco Nord")
    world.at("2026-11-26 18:00")
    await world.cancel_session("27/11")
    await world.open_day(date(2026, 11, 27))
    assert world.tg.calls_of("sendPoll") == []


@covers(CAP, "Annullamento", "Annullamento con sondaggio aperto")
async def test_cancel_with_open_poll(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(THU)
    world.at("2026-11-26 11:00")
    await world.cancel_session("26/11")
    poll = next(m for m in world.topic("campo") if m.poll)
    assert poll.poll is not None and poll.poll["is_closed"]
    assert "annullato" in world.topic("campo")[-1].text.lower()


# --- season ----------------------------------------------------------------------------


@covers(CAP, "Stagione", "Impostazione della stagione", "Consultazione")
async def test_set_and_show_season(world: World) -> None:
    await world.say(ADMIN, "/stagione 01/09/2026 30/06/2027")
    assert "01/09/2026" in world.last_private(ADMIN).text
    assert "30/06/2027" in world.last_private(ADMIN).text
    await world.say(ADMIN, "/stagione")
    assert "01/09/2026 – 30/06/2027" in world.last_private(ADMIN).text


@covers(CAP, "Stagione", "Date invertite")
async def test_inverted_season(world: World) -> None:
    await world.say(ADMIN, "/stagione 30/06/2027 01/09/2026")
    await world.say(ADMIN, "/stagione")
    assert "non impostata" in world.last_private(ADMIN).text


@covers(CAP, "Stagione", "Non admin")
async def test_season_non_admin(world: World) -> None:
    await world.say(MARIO, "/stagione 01/09/2026 30/06/2027")
    assert "riservato" in world.last_private(MARIO).text
    await world.say(ADMIN, "/stagione")
    assert "non impostata" in world.last_private(ADMIN).text


@covers(CAP, "Ricorrenze limitate alla stagione", "Fine stagione", "Stagione accorciata")
async def test_season_end_and_shortened(world: World) -> None:
    await world.add_recurring("mar 20:00-22:00 Parco Nord")
    await world.say(ADMIN, "/stagione 01/09/2026 30/11/2026")
    assert await _planned(world) == []  # 01/12 and 08/12 removed, no poll yet
    world.at("2027-06-25 10:00")
    await world.say(ADMIN, "/stagione 01/09/2026 30/06/2027")
    await world.materialize(date(2027, 6, 25))
    assert [d for d, *_ in await _planned(world)] == [date(2027, 6, 29)]


@covers(CAP, "Ricorrenze limitate alla stagione", "Allenamento con sondaggio già inviato")
async def test_season_keeps_session_with_poll(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(THU)
    await world.say(ADMIN, "/stagione 01/12/2026 30/06/2027")
    # Today is outside the new season but keeps its poll; 03/12 is inside the season.
    assert [d for d, *_ in await _planned(world)] == [THU, date(2026, 12, 3)]


@covers(CAP, "Ricorrenze limitate alla stagione", "Inizio stagione")
async def test_season_start(world: World) -> None:
    world.at("2026-08-25 10:00")
    await world.say(ADMIN, "/stagione 01/09/2026 30/06/2027")
    await world.add_recurring("mar 20:00-22:00 Parco Nord")
    assert [d for d, *_ in await _planned(world)] == [date(2026, 9, 1)]  # not 25/08


@covers(CAP, "Ricorrenze limitate alla stagione", "Extra fuori stagione")
async def test_extra_outside_season(world: World) -> None:
    await world.say(ADMIN, "/stagione 01/09/2026 30/06/2027")
    await world.add_extra("15/07/2027 10:00-12:00 Spiaggia")
    assert [d for d, *_ in await _planned(world)] == [date(2027, 7, 15)]


# --- Google Maps links -----------------------------------------------------------------


@covers(CAP, "Posizione da link Google Maps", "Link lungo")
async def test_long_maps_link(world: World) -> None:
    await world.add_extra(
        "28/11/2026 20:00-22:00 Parco Nord",
        place="https://www.google.com/maps/place/Parco+Nord/@45.5279,9.2019,17z",
    )
    assert await _coords(world, date(2026, 11, 28)) == (45.5279, 9.2019)


@covers(CAP, "Posizione da link Google Maps", "Link corto")
async def test_short_maps_link(world: World) -> None:
    def google(request: httpx.Request) -> httpx.Response:
        if request.url.host == "maps.app.goo.gl":
            target = "https://www.google.com/maps/place/X/data=!3d45.51!4d9.21"
            return httpx.Response(302, headers={"Location": target})
        return httpx.Response(200, text="<html/>")

    world.http_handler = google
    await world.add_extra("28/11/2026 20:00-22:00 Parco Nord", place="https://maps.app.goo.gl/abc")
    assert await _coords(world, date(2026, 11, 28)) == (45.51, 9.21)


@covers(
    CAP, "Posizione da link Google Maps", "Link senza coordinate", "Link corto non raggiungibile"
)
async def test_bad_links_ask_again(world: World) -> None:
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("slow", request=request)

    world.http_handler = slow
    await world.say(ADMIN, "/allenamento_extra")
    await world.say(ADMIN, "28/11/2026 20:00-22:00 Parco Nord")
    for bad in (
        "https://www.google.com/maps/place/Parco+Nord",
        "https://example.com/@45.5,9.2",
        "https://maps.app.goo.gl/abc",
    ):
        await world.say(ADMIN, bad)
        reply = world.last_private(ADMIN).text
        assert "Google Maps" in reply or "posizione" in reply
        assert await _planned(world) == []
    await world.location(ADMIN, 45.5, 9.2)  # still on the location step
    assert await _coords(world, date(2026, 11, 28)) == (45.5, 9.2)


# --- display of the end time -------------------------------------------------------------


@covers(CAP, "Visualizzazione dell'orario di fine", "Sondaggio con intervallo")
async def test_poll_shows_range(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(THU)
    info, poll = world.topic("campo")[-2:]
    assert "20:00–22:00" in info.text and "20:00–22:00" in poll.text


@covers(CAP, "Visualizzazione dell'orario di fine", "Allenamento senza fine")
@covers("field-attendance", "Formato del messaggio informativo", "Luogo senza coordinate")
async def test_session_saved_without_end(world: World) -> None:
    await world.setup_topics()
    async with world.db.begin() as db:  # data from before end times existed
        db.add(TrainingSession(date=THU, start_time=time(20), location_name="Vecchio"))
    await world.open_day(THU)
    info, poll = world.topic("campo")[-2:]
    assert "🕗 20:00\n" in info.text and "–22" not in info.text
    assert "\n📍 Vecchio\n" in info.text  # no coordinates: no Maps link
    assert "ore 20:00 – Vecchio" in poll.text
    await world.say(MARIO, "/allenamento oggi")
    assert "\n🕗 20:00\n📍 Vecchio\n" in world.last_private(MARIO).text
