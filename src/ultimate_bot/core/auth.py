"""Coach/captain detection: admins of the configured group, cached."""

import logging
import time
from collections.abc import Callable

from telegram import Bot
from telegram.error import TelegramError

from ultimate_bot.config import ADMIN_CACHE_TTL_SECONDS

log = logging.getLogger(__name__)


class AdminCache:
    def __init__(
        self,
        group_chat_id: int,
        ttl: float = ADMIN_CACHE_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._group_chat_id = group_chat_id
        self._ttl = ttl
        self._clock = clock
        self._ids: frozenset[int] = frozenset()
        self._fetched_at: float | None = None

    async def is_admin(self, bot: Bot, user_id: int) -> bool:
        now = self._clock()
        if self._fetched_at is None or now - self._fetched_at >= self._ttl:
            try:
                admins = await bot.get_chat_administrators(self._group_chat_id)
            except TelegramError:
                log.exception("Cannot fetch group administrators")
                # Fail closed on first fetch, keep the stale list otherwise.
                if self._fetched_at is None:
                    return False
            else:
                self._ids = frozenset(a.user.id for a in admins)
                self._fetched_at = now
        return user_id in self._ids
