from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from telegram import Bot

from tests.conftest import make_player
from tests.scenarios.coverage import covers
from tests.test_scoring_auth import NOW, TOKEN, init_data
from ultimate_bot.config import TZ, Settings
from ultimate_bot.core.auth import AdminCache
from ultimate_bot.core.types import AppContext
from ultimate_bot.db.base import Base, create_engine, create_sessionmaker
from ultimate_bot.db.models import SOURCE_ADMIN, FieldAttendance, TrainingSession
from ultimate_bot.features.scoring.api import build_api

CAP = "match-scoring"
ADMIN_TG, PLAYER_TG = 42, 7
TRAINING = "Accesso di tutti i giocatori durante l'allenamento"
CID = "0b6a3c3e-1111-4222-8333-444455556666"


class StubAdmins(AdminCache):
    def __init__(self) -> None:
        super().__init__(-1)
        self.ids = {ADMIN_TG}

    async def is_admin(self, bot: Bot, user_id: int) -> bool:
        return user_id in self.ids


@dataclass
class Api:
    client: httpx.AsyncClient
    db: async_sessionmaker[AsyncSession]
    admins: StubAdmins
    players: list[int]

    async def call(self, method: str, url: str, user: int = ADMIN_TG, **kw: Any) -> httpx.Response:
        headers = {"Authorization": f"tma {init_data(user)}"}
        return await self.client.request(method, url, headers=headers, **kw)


@pytest.fixture
async def api() -> AsyncIterator[Api]:
    engine = create_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    db = create_sessionmaker(engine)
    async with db.begin() as s:
        ids = [(await make_player(s, i, f"N{i}", f"C{i}")).id for i in (1, 2, 3)]
        training = TrainingSession(date=date(2026, 11, 10), start_time=time(20), location_name="X")
        s.add(training)
        await s.flush()
        s.add(
            FieldAttendance(
                session_id=training.id, player_id=ids[0], present=True, source=SOURCE_ADMIN
            )
        )
    settings = Settings(bot_token=SecretStr(TOKEN), group_chat_id=-1, _env_file=None)
    admins = StubAdmins()
    ctx = AppContext(settings=settings, db=db, admins=admins, http=httpx.AsyncClient())
    app = build_api(ctx, Bot(TOKEN), clock=lambda: NOW + 10)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
        yield Api(client, db, admins, ids)
    await ctx.http.aclose()
    await engine.dispose()


def point(players: list[int], *events: tuple[int, str]) -> dict[str, Any]:
    return {"line": "O", "players": players, "events": [list(e) for e in events]}


async def test_auth_is_required(api: Api) -> None:
    assert (await api.client.get("/api/players")).status_code == 401
    bad = {"Authorization": "tma " + init_data(ADMIN_TG, token="9:X")}
    assert (await api.client.get("/api/players", headers=bad)).status_code == 401
    assert (await api.call("GET", "/api/players", user=PLAYER_TG)).status_code == 403
    page = await api.client.get("/app/")
    assert page.status_code == 200 and "<title>" in page.text  # the page itself is public


@covers(CAP, "Accesso ai dati solo da admin autenticati", "Admin rimosso")
async def test_removed_admin_cannot_save(api: Api) -> None:
    created = await api.call(
        "POST", "/api/matches", json={"client_id": CID, "kind": "training", "date": "2026-11-10"}
    )
    mid = created.json()["id"]
    api.admins.ids.clear()
    saved = await api.call("PUT", f"/api/matches/{mid}/points/1", json=point([api.players[0]]))
    assert saved.status_code == 403
    api.admins.ids.add(ADMIN_TG)
    assert (await api.call("GET", f"/api/matches/{mid}")).json()["points"] == []


@covers(
    CAP, "Creazione e scelta della partita", "Nuova partita di torneo", "Riprendere una partita"
)
@covers(CAP, "Inserimento di un punto", "Punto con meta e difesa")
async def test_full_flow(api: Api) -> None:
    a, b, c = api.players
    assert [p["name"] for p in (await api.call("GET", "/api/players")).json()] == [
        "C1 N1",
        "C2 N2",
        "C3 N3",
    ]
    assert (await api.call("GET", "/api/attendance?date=2026-11-10")).json() == [a]

    body = {
        "client_id": CID,
        "kind": "tournament",
        "date": "2026-11-10",
        "tournament": "SerieA",
        "opponent": "Padova",
        "present": [a, b, c],
    }
    first = (await api.call("POST", "/api/matches", json=body)).json()
    again = (await api.call("POST", "/api/matches", json=body)).json()
    assert first["id"] == again["id"] and first["present"] == [a, b, c]
    mid = first["id"]

    r = await api.call(
        "PUT", f"/api/matches/{mid}/points/1", json=point([a, b], (a, "D"), (b, "A"), (c, "M"))
    )
    assert r.status_code == 200 and r.json()["score"] == [1, 0]
    await api.call("PUT", f"/api/matches/{mid}/points/2", json=point([a]))
    await api.call("POST", f"/api/matches/{mid}/points/2/insert")
    await api.call("DELETE", f"/api/matches/{mid}/points/2")
    await api.call("PUT", f"/api/matches/{mid}/players", json={"players": [a]})
    patch = {
        "kind": "tournament",
        "date": "2026-11-11",
        "tournament": "SerieA",
        "opponent": "Padova",
        "finished": True,
    }
    full = (await api.call("PATCH", f"/api/matches/{mid}", json=patch)).json()
    assert full["date"] == "2026-11-11" and full["finished"] and full["score"] == [1, 1]
    assert full["present"] == [a] and [p["number"] for p in full["points"]] == [1, 2]
    assert full["points"][0]["events"] == [[a, "D"], [b, "A"], [c, "M"]]

    listed = (await api.call("GET", "/api/matches?since=2026-11-01")).json()
    assert [m["id"] for m in listed] == [mid]


async def test_validation_errors(api: Api) -> None:
    a = api.players[0]
    bad_create = [
        {"client_id": "nope", "kind": "training", "date": "2026-11-10"},
        {"client_id": CID, "kind": "calcetto", "date": "2026-11-10"},
        {"client_id": CID, "kind": "training", "date": "ieri"},
    ]
    for body in bad_create:
        assert (await api.call("POST", "/api/matches", json=body)).status_code == 422
    mid = (
        await api.call(
            "POST",
            "/api/matches",
            json={"client_id": CID, "kind": "training", "date": "2026-11-10"},
        )
    ).json()["id"]
    url = f"/api/matches/{mid}/points"
    for n, body in (
        (1, point([a], (a, "X"))),
        (3, point([a])),
        (1, {"events": "M"}),
        (1, {**point([a]), "hang_time": 99}),
    ):
        r = await api.call("PUT", f"{url}/{n}", json=body)
        assert r.status_code == 422 and r.json()["error"]
    assert (await api.call("PUT", f"{url}/1", content=b"{")).status_code == 422
    assert (await api.call("GET", "/api/matches/999")).status_code == 404


@covers(
    CAP, "Chiari contro scuri in allenamento", "Assegnazione delle squadre", "Squadra non valida"
)
async def test_training_teams(api: Api) -> None:
    rossi, bianchi, verdi = api.players
    body = {"client_id": CID, "kind": "training", "date": "2026-11-10", "present": [rossi, bianchi]}
    mid = (await api.call("POST", "/api/matches", json=body)).json()["id"]
    teams = {"players": [rossi, bianchi], "teams": {str(rossi): "light", str(bianchi): "dark"}}
    assert (await api.call("PUT", f"/api/matches/{mid}/players", json=teams)).status_code == 200
    for n, scorer in ((1, rossi), (2, bianchi), (3, bianchi)):
        await api.call("PUT", f"/api/matches/{mid}/points/{n}", json=point([scorer], (scorer, "M")))
    full = (await api.call("GET", f"/api/matches/{mid}")).json()
    assert full["teams"] == {str(rossi): "light", str(bianchi): "dark"}
    assert full["team_score"] == [1, 2]

    bad = [
        {"players": [rossi], "teams": {str(rossi): "rossi"}},
        {"players": [rossi], "teams": {str(verdi): "dark"}},
        {"players": [rossi], "teams": ["light"]},
    ]
    for b in bad:
        assert (await api.call("PUT", f"/api/matches/{mid}/players", json=b)).status_code == 422
    assert (await api.call("GET", f"/api/matches/{mid}")).json()["teams"] == full["teams"]


async def test_attendance_default_skips_staff_and_unregistered(api: Api) -> None:
    """A present coach would make the whole training match be refused on save."""
    async with api.db.begin() as s:
        coach = await make_player(s, 90, "Ada", "Coach")
        coach.staff = True
        guest = await make_player(s, 91, "Gino", "Ospite", registered=False)
        for pid in (coach.id, guest.id):
            s.add(FieldAttendance(session_id=1, player_id=pid, present=True, source=SOURCE_ADMIN))
    present = (await api.call("GET", "/api/attendance?date=2026-11-10")).json()
    assert present == [api.players[0]]
    created = await api.call(
        "POST",
        "/api/matches",
        json={"client_id": CID, "kind": "training", "date": "2026-11-10", "present": present},
    )
    assert created.status_code == 200


@covers(
    CAP, "Accesso di tutti i giocatori durante l'allenamento", "Giocatore durante l'allenamento"
)
@covers(CAP, TRAINING, "Giocatore fuori orario")
@covers(
    CAP,
    "Accesso di tutti i giocatori durante l'allenamento",
    "Non registrato durante l'allenamento",
)
async def test_players_use_the_api_only_during_training(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with api.db.begin() as s:
        await make_player(s, PLAYER_TG, "Pia", "Verdi")
    stranger = 99
    clock = {"at": datetime(2026, 11, 10, 20, 30, tzinfo=TZ)}  # training 20:00 (no end time)
    monkeypatch.setattr("ultimate_bot.features.scoring.api.now", lambda: clock["at"])
    assert (await api.call("GET", "/api/players", user=PLAYER_TG)).status_code == 200
    assert (await api.call("GET", "/api/players", user=stranger)).status_code == 403
    clock["at"] = datetime(2026, 11, 10, 19, 30, tzinfo=TZ)  # 30 min before
    assert (await api.call("GET", "/api/players", user=PLAYER_TG)).status_code == 200
    clock["at"] = datetime(2026, 11, 10, 23, 5, tzinfo=TZ)  # 3 h after the start
    assert (await api.call("GET", "/api/players", user=PLAYER_TG)).status_code == 403
    clock["at"] = datetime(2026, 11, 11, 20, 30, tzinfo=TZ)  # another day
    assert (await api.call("GET", "/api/players", user=PLAYER_TG)).status_code == 403


DIRECT = "Avvio diretto della partita di allenamento"


@covers(CAP, DIRECT, "Durante l'allenamento")
@covers(CAP, DIRECT, "Fuori orario")
async def test_training_now_flag(api: Api, monkeypatch: pytest.MonkeyPatch) -> None:
    clock = {"at": datetime(2026, 11, 10, 20, 30, tzinfo=TZ)}
    monkeypatch.setattr("ultimate_bot.features.scoring.api.now", lambda: clock["at"])
    on = (await api.call("GET", "/api/training-now")).json()
    assert on["training"] is True and len(on["date"]) == 10
    clock["at"] = datetime(2026, 11, 10, 15, 0, tzinfo=TZ)
    assert (await api.call("GET", "/api/training-now")).json()["training"] is False
