"""HTTP API of the match scorer Mini App. Telegram adapter only: parsing, auth, JSON.

Every /api/ request carries `Authorization: tma <initData>`; the sender must be an admin
of the group, or a registered player while a field training runs.
Rules live in `features/matches/service.py`.
"""

import re
import time
from collections.abc import Awaitable, Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route
from telegram import Bot

from ultimate_bot.core.timeutil import now, today
from ultimate_bot.core.types import AppContext
from ultimate_bot.db.models import Match
from ultimate_bot.features.matches import service
from ultimate_bot.features.matches.service import MatchError, PointDetail, PointInput
from ultimate_bot.features.scoring.auth import InitDataError, verify_init_data

INDEX = Path(__file__).parent / "static" / "index.html"
RECENT_DAYS = 60
MAX_TEXT = 50
UUID = re.compile(r"^[0-9a-fA-F-]{36}$")

Handler = Callable[[Request, AsyncSession], Awaitable[Any]]


class BadRequestError(Exception):
    pass


# --- body parsing ------------------------------------------------------------------------


def _text(body: dict[str, Any], key: str) -> str | None:
    value = body.get(key)
    if value is None or value == "":
        return None
    if not isinstance(value, str) or len(value.strip()) > MAX_TEXT:
        raise BadRequestError(f"{key}: testo di al massimo {MAX_TEXT} caratteri")
    return value.strip() or None


def _day(value: Any, key: str = "date") -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as err:
        raise BadRequestError(f"{key}: data non valida") from err


def _int(value: Any, key: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise BadRequestError(f"{key}: numero intero atteso")
    return value


def _ids(value: Any, key: str) -> list[int]:
    if not isinstance(value, list):
        raise BadRequestError(f"{key}: lista attesa")
    return [_int(v, key) for v in value]


def _bool(value: Any, key: str) -> bool:
    if not isinstance(value, bool):
        raise BadRequestError(f"{key}: vero/falso atteso")
    return value


def _point(body: dict[str, Any]) -> PointInput:
    events = body.get("events", [])
    if not isinstance(events, list) or not all(
        isinstance(e, list) and len(e) == 2 and isinstance(e[1], str) for e in events
    ):
        raise BadRequestError("events: lista di [giocatore, codice] attesa")
    hang = body.get("hang_time")
    if hang is not None and (isinstance(hang, bool) or not isinstance(hang, int | float)):
        raise BadRequestError("hang_time: numero atteso")
    puller = body.get("puller_id")
    return PointInput(
        line=_text(body, "line"),
        players=frozenset(_ids(body.get("players", []), "players")),
        events=tuple((_int(pid, "events"), code.strip().upper()) for pid, code in events),
        puller_id=None if puller is None else _int(puller, "puller_id"),
        hang_time=None if hang is None else float(hang),
    )


async def _json(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except ValueError as err:
        raise BadRequestError("JSON non valido") from err
    if not isinstance(body, dict):
        raise BadRequestError("oggetto JSON atteso")
    return body


# --- views -----------------------------------------------------------------------------------


def _match_json(match: Match, score: tuple[int, int]) -> dict[str, Any]:
    return {
        "id": match.id,
        "client_id": match.client_id,
        "kind": match.kind,
        "date": match.date.isoformat(),
        "tournament": match.tournament,
        "opponent": match.opponent,
        "finished": match.finished,
        "score": list(score),
    }


def _point_json(p: PointDetail) -> dict[str, Any]:
    return {
        "number": p.number,
        "line": p.line,
        "players": sorted(p.on_line),
        "events": [[pid, code] for pid, codes in p.events.items() for code in codes],
        "puller_id": p.puller_id,
        "hang_time": p.hang_time,
        "scored": p.scored,
    }


async def _match(session: AsyncSession, request: Request) -> Match:
    match = await session.get(Match, int(request.path_params["match_id"]))
    if match is None:
        raise HTTPException(404, "Partita inesistente")
    return match


async def _full_match(session: AsyncSession, match: Match) -> dict[str, Any]:
    return {
        **_match_json(match, await service.match_score(session, match)),
        "present": await service.present_players(session, match.id),
        "teams": {str(pid): t for pid, t in (await service.match_teams(session, match.id)).items()},
        "team_score": list(await service.team_score(session, match.id)),
        "points": [_point_json(p) for p in await service.match_points(session, match.id)],
    }


async def players(request: Request, session: AsyncSession) -> Any:
    return [{"id": p.id, "name": p.full_name} for p in await service.scorer_players(session)]


async def training_now(request: Request, session: AsyncSession) -> Any:
    """Whether a field training is on now: the Mini App then starts a training match directly."""
    return {
        "training": await service.training_in_progress(session, now()),
        "date": today().isoformat(),
    }


async def attendance(request: Request, session: AsyncSession) -> Any:
    return await service.training_present(session, _day(request.query_params.get("date")))


async def list_matches(request: Request, session: AsyncSession) -> Any:
    since = request.query_params.get("since")
    start = _day(since, "since") if since else today() - timedelta(days=RECENT_DAYS)
    found = await service.matches_between(session, start, date.max)
    return [_match_json(m, await service.match_score(session, m)) for m in found]


async def create_match(request: Request, session: AsyncSession) -> Any:
    body = await _json(request)
    client_id = body.get("client_id")
    if not isinstance(client_id, str) or not UUID.match(client_id):
        raise BadRequestError("client_id: uuid atteso")
    match = await service.create_match(
        session,
        client_id,
        str(body.get("kind")),
        _day(body.get("date")),
        _text(body, "tournament"),
        _text(body, "opponent"),
        _ids(body.get("present", []), "present"),
    )
    return await _full_match(session, match)


async def get_match(request: Request, session: AsyncSession) -> Any:
    return await _full_match(session, await _match(session, request))


async def update_match(request: Request, session: AsyncSession) -> Any:
    match, body = await _match(session, request), await _json(request)
    await service.update_match(
        session,
        match,
        str(body.get("kind")),
        _day(body.get("date")),
        _text(body, "tournament"),
        _text(body, "opponent"),
        _bool(body.get("finished"), "finished"),
    )
    return await _full_match(session, match)


async def set_present(request: Request, session: AsyncSession) -> Any:
    match, body = await _match(session, request), await _json(request)
    teams = body.get("teams") or {}
    if not isinstance(teams, dict) or not all(isinstance(t, str) for t in teams.values()):
        raise BadRequestError("teams: oggetto {giocatore: squadra} atteso")
    try:
        by_player = {int(pid): team for pid, team in teams.items()}
    except ValueError as err:
        raise BadRequestError("teams: id giocatore non valido") from err
    await service.set_present(session, match.id, _ids(body.get("players"), "players"), by_player)
    return await _full_match(session, match)


async def put_point(request: Request, session: AsyncSession) -> Any:
    match, body = await _match(session, request), await _json(request)
    await service.put_point(session, match.id, int(request.path_params["n"]), _point(body))
    return await _full_match(session, match)


async def delete_point(request: Request, session: AsyncSession) -> Any:
    match = await _match(session, request)
    await service.delete_point(session, match.id, int(request.path_params["n"]))
    return await _full_match(session, match)


async def insert_point(request: Request, session: AsyncSession) -> Any:
    match = await _match(session, request)
    await service.insert_point(session, match.id, int(request.path_params["n"]))
    return await _full_match(session, match)


# --- app -------------------------------------------------------------------------------------


def build_api(ctx: AppContext, bot: Bot, clock: Callable[[], float] = time.time) -> Starlette:
    token = ctx.settings.bot_token.get_secret_value()

    async def admin_id(request: Request) -> int:
        scheme, _, init_data = request.headers.get("authorization", "").partition(" ")
        try:
            if scheme != "tma":
                raise InitDataError("missing")
            user_id = verify_init_data(init_data, token, clock())
        except InitDataError as err:
            raise HTTPException(401, "Riapri l'app da /partita") from err
        if await ctx.admins.is_admin(bot, user_id):
            return user_id
        async with ctx.db() as session:
            if await service.can_score_at_training(session, user_id, now()):
                return user_id
        raise HTTPException(403, "Riservato a coach e capitani, o a tutti durante l'allenamento")

    def endpoint(handler: Handler) -> Callable[[Request], Awaitable[Response]]:
        async def run(request: Request) -> Response:
            await admin_id(request)
            try:
                # One transaction per request: a rejected point leaves nothing behind.
                async with ctx.db.begin() as session:
                    return JSONResponse(await handler(request, session))
            except (BadRequestError, MatchError) as err:
                return JSONResponse({"error": str(err)}, status_code=422)

        return run

    async def index(request: Request) -> Response:
        return FileResponse(INDEX, headers={"Cache-Control": "no-cache"})

    async def to_index(request: Request) -> Response:
        return RedirectResponse("/app/")

    async def http_error(request: Request, exc: Exception) -> Response:
        assert isinstance(exc, HTTPException)
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

    point = "/api/matches/{match_id:int}/points/{n:int}"
    return Starlette(
        routes=[
            Route("/app", to_index),
            Route("/app/", index),
            Route("/api/players", endpoint(players)),
            Route("/api/training-now", endpoint(training_now)),
            Route("/api/attendance", endpoint(attendance)),
            Route("/api/matches", endpoint(list_matches)),
            Route("/api/matches", endpoint(create_match), methods=["POST"]),
            Route("/api/matches/{match_id:int}", endpoint(get_match)),
            Route("/api/matches/{match_id:int}", endpoint(update_match), methods=["PATCH"]),
            Route("/api/matches/{match_id:int}/players", endpoint(set_present), methods=["PUT"]),
            Route(point, endpoint(put_point), methods=["PUT"]),
            Route(point, endpoint(delete_point), methods=["DELETE"]),
            Route(point + "/insert", endpoint(insert_point), methods=["POST"]),
        ],
        exception_handlers={HTTPException: http_error},
    )
