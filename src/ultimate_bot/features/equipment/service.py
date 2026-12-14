"""Equipment duty: who brings discs, cones and bibs, chosen when the field poll closes."""

import random
from collections.abc import Mapping
from datetime import date, timedelta
from itertools import groupby

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.config import EQUIPMENT_DUTY_COUNT, EQUIPMENT_WINDOW_DAYS
from ultimate_bot.core.timeutil import fmt_date, fmt_time
from ultimate_bot.db.models import BY_SURNAME, SESSION_SCHEDULED, EquipmentDuty, Player
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.field_attendance import service as attendance
from ultimate_bot.features.roster import service as roster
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
    """Pick and store the duty players of a closed session among the present non-staff.

    Empty if cancelled or no athlete came.
    """
    if training.status != SESSION_SCHEDULED:
        return []
    # Staff never carries the equipment: only athletes are candidates.
    athletes = {p.id for p in await roster.athletes(session)}
    extras = await extra_ids(session, training.id)
    present = await attendance.present_ids(session, training.id) & athletes - extras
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


async def extra_ids(session: AsyncSession, session_id: int) -> set[int]:
    result = await session.execute(
        select(EquipmentDuty.player_id).where(
            EquipmentDuty.session_id == session_id, EquipmentDuty.extra.is_(True)
        )
    )
    return set(result.scalars())


async def on_duty(session: AsyncSession, session_id: int) -> list[Player]:
    result = await session.execute(
        select(Player)
        .join(EquipmentDuty, EquipmentDuty.player_id == Player.id)
        .where(EquipmentDuty.session_id == session_id)
        .order_by(*BY_SURNAME)
    )
    return list(result.scalars())


async def reassign(
    session: AsyncSession, training: Session, rng: random.Random | None = None
) -> list[Player]:
    """Pick again from who is present now, keeping the extras. Returns everyone on duty."""
    await session.execute(
        delete(EquipmentDuty).where(
            EquipmentDuty.session_id == training.id, EquipmentDuty.extra.is_(False)
        )
    )
    await assign(session, training, rng)
    return await on_duty(session, training.id)


async def add_extra(session: AsyncSession, training: Session, player_id: int) -> Player | None:
    """Put a late-added player on duty on top of the picked ones. None if not eligible."""
    player = await session.get(Player, player_id)
    if player is None or player.staff or training.status != SESSION_SCHEDULED:
        return None
    if await session.get(EquipmentDuty, (training.id, player_id)) is not None:
        return None
    session.add(EquipmentDuty(session_id=training.id, player_id=player_id, extra=True))
    await session.flush()
    return player


async def last_held(session: AsyncSession, today: date, days: int = 30) -> Session | None:
    """The most recent held training of the last `days` days, today's once its poll closed."""
    held = await stats.held_sessions(session, today - timedelta(days=days - 1), today, today)
    return held[-1] if held else None


DUTIES = (
    "Gestire le chiavi del campo",
    "Chiudere luci e spogliatoi a fine allenamento",
    "Preoccuparsi che lo spogliatoio vada chiuso",
    "Raccogliere tutti cinesini e dischi",
    "Contare i dischi a fine allenamento",
    "Mettere via la sacca con dentro tutti cinesini e dischi",
)


def duty_text(training: Session, mentions: list[str], updated: bool = False) -> str:
    """Group message listing the duty players (already HTML: mentions are escaped)."""
    title = "Responsabili materiale aggiornati" if updated else "Responsabili materiale"
    when = f"del {fmt_date(training.date)} " if updated else ""
    return (
        f"🎒 <b>{title}</b> per l'allenamento {when}delle {fmt_time(training.start_time)}: "
        f"{', '.join(mentions)}\n\n<b>Compiti responsabili materiale</b>\n"
        + "\n".join(f"- {duty}" for duty in DUTIES)
    )


def extra_text(training: Session, mention: str) -> str:
    """Group message for a player an admin added after the poll closed."""
    return (
        f"🎒 {mention} è stato aggiunto ai <b>responsabili materiale</b> per l'allenamento "
        f"delle {fmt_time(training.start_time)}: si è segnato in ritardo."
    )
