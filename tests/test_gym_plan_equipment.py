import random

from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.features.equipment.service import pick
from ultimate_bot.features.gym_plan import service as gym_plan


def test_is_allowed() -> None:
    assert gym_plan.is_allowed("Scheda.PDF", None)
    assert gym_plan.is_allowed("scheda.xlsx", None)
    assert gym_plan.is_allowed(None, "application/pdf")
    assert not gym_plan.is_allowed("scheda.xls", "application/vnd.ms-excel")
    assert not gym_plan.is_allowed(None, None)


async def test_latest_is_newest(db: AsyncSession) -> None:
    assert await gym_plan.latest(db) is None
    await gym_plan.add(db, "a", "a.pdf", 1)
    await gym_plan.add(db, "b", "b.xlsx", 1)
    plan = await gym_plan.latest(db)
    assert plan is not None and plan.file_id == "b"


def test_pick_everyone_when_few() -> None:
    assert sorted(pick({1: 5, 2: 0, 3: 9}, {}, random.Random(0))) == [1, 2, 3]


def test_pool_is_least_present_plus_ties() -> None:
    # 4th least present has 2: player 5 ties and joins the pool, player 6 stays out.
    presences = {1: 0, 2: 1, 3: 1, 4: 2, 5: 2, 6: 3}
    seen: set[int] = set()
    for seed in range(30):
        chosen = pick(presences, {}, random.Random(seed))
        assert len(chosen) == 4 and set(chosen) < {1, 2, 3, 4, 5}
        seen |= set(chosen)
    assert seen == {1, 2, 3, 4, 5}


def test_fewest_duties_tier_then_next_tier_at_random() -> None:
    presences = dict.fromkeys(range(1, 7), 1)
    duties = {1: 0, 2: 0, 3: 0, 4: 1, 5: 1, 6: 2}
    seen: set[int] = set()
    for seed in range(30):
        chosen = set(pick(presences, duties, random.Random(seed)))
        assert {1, 2, 3} < chosen and len(chosen) == 4 and 6 not in chosen
        seen |= chosen
    assert {4, 5} <= seen  # the second tier is really drawn


def test_large_first_tier_is_sampled() -> None:
    chosen = pick(dict.fromkeys(range(10), 0), {9: 1}, random.Random(1))
    assert len(chosen) == 4 and 9 not in chosen
