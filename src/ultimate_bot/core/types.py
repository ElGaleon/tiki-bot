"""Shared typing aliases and the per-application context object."""

from dataclasses import dataclass
from typing import Any, cast

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from telegram.ext import Application, ContextTypes, ExtBot, JobQueue

from ultimate_bot.config import Settings
from ultimate_bot.core.auth import AdminCache

Ctx = ContextTypes.DEFAULT_TYPE
App = Application[ExtBot[None], Ctx, dict[Any, Any], dict[Any, Any], dict[Any, Any], JobQueue[Ctx]]


@dataclass
class AppContext:
    settings: Settings
    db: async_sessionmaker[AsyncSession]
    admins: AdminCache
    http: httpx.AsyncClient

    @property
    def group_id(self) -> int:
        return self.settings.group_chat_id


APP_KEY = "app"


def app_ctx(context: Ctx) -> AppContext:
    return cast(AppContext, context.bot_data[APP_KEY])
