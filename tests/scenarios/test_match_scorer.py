"""/partita and the scorer server living inside the bot process."""

import asyncio
import socket
from datetime import date

import httpx

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, MARIO, World
from ultimate_bot.features.scoring import server

CAP = "match-scoring"
OPEN = "Apertura della Mini App"
URL = "https://partite.example.com"


@covers(CAP, OPEN, "Admin in privato")
async def test_admin_gets_the_app_button(world: World) -> None:
    world.ctx.settings.webapp_base_url = URL + "/"
    await world.say(ADMIN, "/partita")
    [button] = world.last_private(ADMIN).buttons()
    assert button["web_app"] == {"url": f"{URL}/app/"}


@covers(CAP, OPEN, "Non admin")
async def test_player_is_refused(world: World) -> None:
    world.ctx.settings.webapp_base_url = URL
    await world.register(MARIO)
    await world.say(MARIO, "/partita")
    reply = world.last_private(MARIO)
    assert "riservato" in reply.text and not reply.buttons()


async def test_not_configured(world: World) -> None:
    await world.say(ADMIN, "/partita")
    assert "non è configurata" in world.last_private(ADMIN).text
    await server.start(world.app)  # no base URL: no server
    assert server.SERVER_KEY not in world.app.bot_data


async def test_server_starts_and_stops_with_the_bot(world: World) -> None:
    world.ctx.settings.webapp_base_url = URL
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = int(sock.getsockname()[1])
    await server.start(world.app, port=port)
    srv, task = world.app.bot_data[server.SERVER_KEY]
    for _ in range(500):  # uvicorn exposes no startup event
        if srv.started:
            break
        await asyncio.sleep(0.01)
    async with httpx.AsyncClient() as client:
        r = await client.get(f"http://127.0.0.1:{port}/api/players")
    assert r.status_code == 401
    await server.stop(world.app)
    assert task.done() and server.SERVER_KEY not in world.app.bot_data


TRAINING = "Accesso di tutti i giocatori durante l'allenamento"


async def _training_day(world: World) -> None:
    world.ctx.settings.webapp_base_url = URL
    await world.setup_topics()
    await world.register(MARIO)
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(date(2026, 11, 26))


@covers(CAP, TRAINING, "Giocatore durante l'allenamento")
async def test_player_gets_the_button_during_training(world: World) -> None:
    await _training_day(world)
    world.at("2026-11-26 20:30")
    await world.say(MARIO, "/partita")
    [button] = world.last_private(MARIO).buttons()
    assert button["web_app"] == {"url": f"{URL}/app/"}


@covers(CAP, TRAINING, "Giocatore fuori orario")
async def test_player_refused_outside_training(world: World) -> None:
    await _training_day(world)
    for moment in ("2026-11-26 15:00", "2026-11-26 23:30"):
        world.at(moment)
        await world.say(MARIO, "/partita")
        reply = world.last_private(MARIO)
        assert "riservato" in reply.text and not reply.buttons()


@covers(CAP, TRAINING, "Allenamento annullato")
async def test_player_refused_when_training_is_cancelled(world: World) -> None:
    await _training_day(world)
    await world.cancel_session("26/11")
    world.at("2026-11-26 20:30")
    await world.say(MARIO, "/partita")
    assert not world.last_private(MARIO).buttons()
