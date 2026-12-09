"""Run the scorer API inside the bot process, on the bot's event loop."""

import asyncio
import contextlib
import logging
from collections.abc import Iterator

import uvicorn

from ultimate_bot.config import SCORER_PORT
from ultimate_bot.core.types import APP_KEY, App, AppContext
from ultimate_bot.features.scoring.api import build_api

log = logging.getLogger(__name__)
SERVER_KEY = "scorer_server"


class _Server(uvicorn.Server):
    # shortcut: overrides an internal uvicorn hook (pinned <0.56); a test covers the shutdown.
    @contextlib.contextmanager
    def capture_signals(self) -> Iterator[None]:
        yield  # SIGINT/SIGTERM belong to PTB's run_polling, which stops us in post_shutdown


async def start(app: App, port: int = SCORER_PORT) -> None:
    ctx: AppContext = app.bot_data[APP_KEY]
    if not ctx.settings.webapp_base_url:
        return
    config = uvicorn.Config(
        build_api(ctx, app.bot), host="0.0.0.0", port=port, log_level="warning", access_log=False
    )
    server = _Server(config)
    app.bot_data[SERVER_KEY] = (server, asyncio.create_task(server.serve()))
    log.info("Match scorer API listening on port %s", port)


async def stop(app: App) -> None:
    running = app.bot_data.pop(SERVER_KEY, None)
    if running is None:
        return
    server, task = running
    server.should_exit = True
    await task
