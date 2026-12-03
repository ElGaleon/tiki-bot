from datetime import date

from tests.scenarios.coverage import covers
from tests.scenarios.world import GIULIA, LUCA, MARIO, STRANGER, World

CAP = "field-carpool"
THU = date(2026, 11, 26)


async def _day(world: World) -> int:
    await world.setup_topics()
    for u in (MARIO, LUCA, GIULIA):
        await world.register(u)
    await world.add_recurring("gio 19:00-21:00 Parco Nord")
    await world.open_day(THU)
    world.at("2026-11-26 10:00")
    return (await world.only_session(THU)).id


def _car_line(world: World, driver: str) -> str:
    return next(line for line in world.board().text.splitlines() if driver in line)


@covers(CAP, "Messaggio passaggi alle 07:00", "Giorno con allenamento")
async def test_message_at_seven(world: World) -> None:
    await _day(world)
    board = world.board()
    assert "Nessuna auto" in board.text
    assert any("Offro passaggio" in label for label in board.labels())
    assert not any("🙋" in label for label in board.labels())


@covers(CAP, "Offerta di un passaggio", "Offerta completa")
@covers(CAP, "Messaggio passaggi alle 07:00", "Ordine delle auto")
async def test_offers_and_order(world: World) -> None:
    await _day(world)
    await world.offer_ride(MARIO, 3, "Piazza Roma", "18:30")
    await world.offer_ride(LUCA, 2, "Stazione", "18:00")
    lines = world.board().text
    assert lines.index("Luca") < lines.index("Mario")  # 18:00 first
    assert "18:30 da Piazza Roma · 3/3 liberi" in _car_line(world, "Mario")


@covers(CAP, "Messaggio passaggi alle 07:00", "Riavvio prima dell'allenamento")
async def test_restart_publishes_missing_message(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 19:00-21:00 Parco Nord")
    world.at("2026-11-26 10:00")
    await world.restart()
    assert "Nessuna auto" in world.board().text


@covers(CAP, "Messaggio passaggi alle 07:00", "Allenamento extra creato in giornata")
async def test_same_day_extra_publishes_message(world: World) -> None:
    await world.setup_topics()
    world.at("2026-11-26 11:00")
    await world.add_extra("26/11/2026 19:00-21:00 Parco Nord")
    assert "19:00–21:00" in world.board().text


@covers(
    CAP,
    "Offerta di un passaggio",
    "Orario non valido",
    "Orario dopo l'inizio",
    "Punto di partenza mancante",
)
async def test_offer_validation_repeats_step(world: World) -> None:
    await _day(world)
    await world.click(MARIO, "Offro passaggio", world.board())
    await world.click(MARIO, "2", world.last_private(MARIO))
    await world.click(MARIO, "niente doccia", world.last_private(MARIO))
    await world.say(MARIO, "x" * 101)
    assert "punto di partenza" in world.last_private(MARIO).text.lower()
    await world.say(MARIO, "Piazza Roma")
    await world.say(MARIO, "18.75")
    assert "HH:MM" in world.last_private(MARIO).text
    await world.say(MARIO, "19:30")
    assert "prima delle 19:00" in world.last_private(MARIO).text
    await world.say(MARIO, "18:15")
    assert "18:15 da Piazza Roma" in world.board().text


@covers(CAP, "Offerta di un passaggio", "Giocatore non registrato")
async def test_unregistered_cannot_offer(world: World) -> None:
    await _day(world)
    await world.click(STRANGER, "Offro passaggio", world.board())
    assert "/registrami" in world.last_private(STRANGER).text
    assert "Nessuna auto" in world.board().text


@covers(CAP, "Offerta di un passaggio", "Offerta già presente in auto altrui")
async def test_passenger_becomes_driver(world: World) -> None:
    await _day(world)
    await world.offer_ride(MARIO, 2, "Piazza", "18:00")
    await world.click(LUCA, "Mario", world.board())
    await world.offer_ride(LUCA, 3, "Stazione", "18:10")
    assert "2/2 liberi" in _car_line(world, "Mario")
    assert "3/3 liberi" in _car_line(world, "Luca")


@covers(
    CAP,
    "Salire e scendere da un'auto",
    "Posto disponibile",
    "Auto piena",
    "Già in un'altra auto",
    "Scendere",
)
async def test_join_full_other_and_leave(world: World) -> None:
    await _day(world)
    await world.offer_ride(MARIO, 2, "Piazza", "18:00")
    await world.click(LUCA, "Mario", world.board())
    assert "1/2 liberi" in _car_line(world, "Mario") and "Luca" in world.board().text
    await world.click(GIULIA, "Mario", world.board())
    await world.register(STRANGER)
    await world.click(STRANGER, "Mario", world.board())
    assert world.last_alert() == "Auto piena"
    await world.offer_ride(STRANGER, 2, "Via Po", "18:20")
    await world.click(LUCA, "Ugo", world.board())
    assert world.last_alert() == "Sei già in un'altra auto"
    await world.click(LUCA, "Mario", world.board())
    assert "1/2 liberi" in _car_line(world, "Mario")


@covers(CAP, "Salire e scendere da un'auto", "Ultimo posto conteso")
async def test_last_seat_race(world: World) -> None:
    await _day(world)
    await world.offer_ride(MARIO, 1, "Piazza", "18:00")
    board = world.board()  # both see "1 libero" on the same message
    await world.click(LUCA, "Mario", board)
    await world.click(GIULIA, "Mario", board)
    assert "0/1 liberi" in _car_line(world, "Mario")
    assert world.tg.alerts().count("Auto piena") == 1
    # The check-then-insert relies on PTB handling updates one at a time: parallel handling
    # overbooks the car (seen with asyncio.gather on process_update), so it must stay off.
    assert world.app.concurrent_updates == 1


@covers(CAP, "Ritiro dell'offerta", "Guidatore ritira con passeggeri")
async def test_withdraw_mentions_passengers(world: World) -> None:
    await _day(world)
    await world.offer_ride(MARIO, 3, "Piazza", "18:00")
    await world.click(LUCA, "Mario", world.board())
    await world.click(GIULIA, "Mario", world.board())
    await world.click(MARIO, "Ritiro offerta", world.board())
    assert "Nessuna auto" in world.board().text
    notice = world.topic("passaggi")[-1].text
    assert f"tg://user?id={LUCA.id}" in notice and f"tg://user?id={GIULIA.id}" in notice


@covers(CAP, "Ritiro dell'offerta", "Altro giocatore tenta il ritiro")
async def test_withdraw_without_offer(world: World) -> None:
    await _day(world)
    await world.offer_ride(MARIO, 3, "Piazza", "18:00")
    await world.click(LUCA, "Ritiro offerta", world.board())
    assert world.last_alert() == "Non hai offerte né richieste da ritirare"
    assert "Mario" in world.board().text


@covers(
    CAP,
    "Assenza libera il posto",
    "Passeggero vota Assente",
    "Guidatore vota Assente",
    "Voto ritirato",
)
async def test_absence_frees_seats(world: World) -> None:
    sid = await _day(world)
    await world.offer_ride(MARIO, 3, "Piazza", "18:00")
    await world.click(LUCA, "Mario", world.board())
    await world.click(GIULIA, "Mario", world.board())
    await world.present(GIULIA, sid)
    await world.vote(GIULIA, sid, [])  # retracted: stays on board
    assert "Giulia" in world.board().text
    await world.absent(LUCA, sid)
    assert "Luca" not in world.board().text
    await world.absent(MARIO, sid)
    assert "Nessuna auto" in world.board().text
    assert f"tg://user?id={GIULIA.id}" in world.topic("passaggi")[-1].text


@covers(CAP, "Annullamento dell'allenamento", "Annullamento con auto offerte")
async def test_cancel_clears_board(world: World) -> None:
    await _day(world)
    await world.offer_ride(MARIO, 3, "Piazza", "18:00")
    await world.offer_ride(LUCA, 2, "Stazione", "18:10")
    await world.cancel_session("26/11")
    board = world.board()
    assert "annullato" in board.text and board.buttons() == []


@covers(
    CAP,
    "Chiusura all'inizio dell'allenamento",
    "Pulsante premuto dopo l'inizio",
    "Orario di inizio",
)
async def test_closes_at_start(world: World) -> None:
    sid = await _day(world)
    await world.offer_ride(MARIO, 3, "Piazza", "18:00")
    await world.click(LUCA, "Mario", world.board())
    board = world.board()
    world.at("2026-11-26 19:01")  # close job not run yet: the callback itself refuses
    await world.click(GIULIA, "Mario", board)
    assert world.last_alert().startswith("Passaggi chiusi")
    await world.start_training(sid)
    final = world.board()
    assert final.buttons() == [] and "Luca" in final.text and "chiusi" in final.text


@covers(CAP, "Doccia dopo l'allenamento", "Guidatore che fa la doccia", "Guidatore senza doccia")
async def test_offer_shows_shower(world: World) -> None:
    await _day(world)
    await world.offer_ride(MARIO, 3, "Piazza", "18:00", shower=True)
    await world.offer_ride(LUCA, 2, "Stazione", "18:10")
    assert "🚿 doccia dopo" in _car_line(world, "Mario")
    assert "niente doccia" in _car_line(world, "Luca")


@covers(CAP, "Richiesta di passaggio", "Richiesta completa", "Punto di partenza non valido")
async def test_request_listed_on_board(world: World) -> None:
    await _day(world)
    await world.click(GIULIA, "Cerco passaggio", world.board())
    await world.say(GIULIA, "x" * 101)
    assert "punto di partenza" in world.last_private(GIULIA).text.lower()
    await world.say(GIULIA, "Stazione")
    text = world.board().text
    assert "Cercano passaggio" in text and "Giulia" in text and "da Stazione" in text


@covers(CAP, "Richiesta di passaggio", "Già a bordo")
async def test_passenger_cannot_request(world: World) -> None:
    await _day(world)
    await world.offer_ride(MARIO, 3, "Piazza", "18:00")
    await world.click(LUCA, "Mario", world.board())
    await world.request_ride(LUCA, "Stazione")
    assert "già a bordo" in world.last_private(LUCA).text
    assert "Cercano passaggio" not in world.board().text


@covers(CAP, "Fine della richiesta", "Sale in un'auto", "Offre un passaggio")
async def test_request_ends_on_ride_or_offer(world: World) -> None:
    await _day(world)
    await world.offer_ride(MARIO, 3, "Piazza", "18:00")
    await world.request_ride(LUCA, "Stazione")
    await world.request_ride(GIULIA, "Centro")
    await world.click(LUCA, "Mario", world.board())
    assert "Stazione" not in world.board().text
    await world.offer_ride(GIULIA, 2, "Centro", "18:10")
    assert "Cercano passaggio" not in world.board().text


@covers(CAP, "Fine della richiesta", "Richiedente assente")
async def test_absent_drops_request(world: World) -> None:
    sid = await _day(world)
    await world.request_ride(LUCA, "Stazione")
    await world.absent(LUCA, sid)
    assert "Cercano passaggio" not in world.board().text


@covers(CAP, "Ritiro dell'offerta", "Ritiro della richiesta")
async def test_withdraw_request(world: World) -> None:
    await _day(world)
    await world.request_ride(LUCA, "Stazione")
    await world.click(LUCA, "Ritiro offerta o richiesta", world.board())
    assert world.last_alert() == "Richiesta ritirata."
    assert "Cercano passaggio" not in world.board().text
