"""Forum topic roles (campo / palestra / generale / passaggi)."""

import logging
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.db.models import Topic

log = logging.getLogger(__name__)

CAMPO = "campo"
PALESTRA = "palestra"
GENERALE = "generale"
PASSAGGI = "passaggi"
ROLES = (CAMPO, PALESTRA, GENERALE, PASSAGGI)


@dataclass(frozen=True)
class TopicTarget:
    thread_id: int | None  # None = forum "General" topic


async def set_topic(session: AsyncSession, key: str, thread_id: int | None) -> None:
    if key not in ROLES:
        raise ValueError(f"Unknown topic role: {key}")
    await session.merge(Topic(key=key, thread_id=thread_id))


async def get_topic(session: AsyncSession, key: str) -> TopicTarget | None:
    topic = await session.get(Topic, key)
    if topic is None:
        log.warning("Topic '%s' not configured: run /imposta_topic %s in the group", key, key)
        return None
    return TopicTarget(topic.thread_id)
