"""Equipment duty: who brings discs, cones and bibs, chosen when the field poll closes."""

import random
from collections.abc import Mapping
from datetime import timedelta
from itertools import groupby

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.config import EQUIPMENT_DUTY_COUNT, EQUIPMENT_WINDOW_DAYS
from ultimate_bot.db.models import BY_SURNAME, SESSION_SCHEDULED, EquipmentDuty, Player
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.field_attendance import service as attendance
from ultimate_bot.features.stats import service as stats


def pick(
    presences: Mapping[int, int],
    duties: Mapping[int, int],
    rng: random.Random,
    n: int = EQUIPMENT_DUTY_COUNT,
) -> list[int]:
    """Choose up to `n` of the players in `presences` (player id -> recent field presences).

    Pool: the `n` least present plus anyone tied with the n-th. Inside the pool, fewest past
    duties first; each tier is drawn at random, the next tier fills what is still missing.
    """
    if len(presences) <= n:
        return list(presences)
    threshold = sorted(presences.values())[n - 1]

    def done(p: int) -> int:
        return duties.get(p, 0)

    pool = sorted((p for p, c in presences.items() if c <= threshold), key=done)
    chosen: list[int] = []
    for _, tier in groupby(pool, key=done):
        group = list(tier)
        missing = n - len(chosen)
        chosen += group if len(group) <= missing else rng.sample(group, missing)
        if len(chosen) == n:
            break
    return chosen


async def assign(
    session: AsyncSession, training: Session, rng: random.Random | None = None
) -> list[Player]:
    """Pick and store the duty players of a closed session. Empty if cancelled or nobody came."""
    if training.status != SESSION_SCHEDULED:
        return []
    present = await attendance.present_ids(session, training.id)
    if not present:
        return []
    day = training.date
    window = await stats.compute(
        session, day - timedelta(days=EQUIPMENT_WINDOW_DAYS - 1), day, today=day
    )
    recent = {s.player.id: s.field_present for s in window}
    duty_rows = await session.execute(
        select(EquipmentDuty.player_id, func.count()).group_by(EquipmentDuty.player_id)
    )
    duties = {player: count for player, count in duty_rows.all()}
    chosen = pick({p: recent.get(p, 0) for p in present}, duties, rng or random.Random())
    session.add_all(EquipmentDuty(session_id=training.id, player_id=p) for p in chosen)
    await session.flush()
    players = await session.execute(
        select(Player).where(Player.id.in_(chosen)).order_by(*BY_SURNAME)
    )
    return list(players.scalars())
