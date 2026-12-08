from datetime import date, time, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import make_player
from ultimate_bot.features.field_attendance import service as attendance
from ultimate_bot.features.gym import service as gym
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.stats import service as stats
from ultimate_bot.features.stats.handlers import monthly_summary_text

MON = date(2026, 11, 2)


async def test_one_checkin_per_day(db: AsyncSession) -> None:
    p = await make_player(db, 1)
    assert await gym.checkin(db, p.id, MON, 10)
    assert not await gym.checkin(db, p.id, MON, 11)
    assert await gym.checkin_dates(db, MON, MON) == {p.id: [MON]}


async def test_admin_toggle(db: AsyncSession) -> None:
    p = await make_player(db, 1)
    await gym.checkin(db, p.id, MON)
    assert not await gym.toggle_admin(db, p.id, MON)
    assert await gym.checkin_dates(db, MON, MON) == {}
    assert await gym.toggle_admin(db, p.id, MON)


def test_weekly_percentage_cap() -> None:
    # 3 sessions in week 1, 1 in week 2 -> (2 + 1) / 4 = 75%.
    dates = [MON, MON + timedelta(days=1), MON + timedelta(days=2), MON + timedelta(days=8)]
    end = MON + timedelta(days=13)
    assert gym.weekly_percentage(dates, MON, end, end + timedelta(days=1)) == 0.75


def test_weekly_percentage_no_finished_week() -> None:
    assert (
        gym.weekly_percentage([MON], MON, MON + timedelta(days=3), MON + timedelta(days=3)) is None
    )


async def test_stats_field_pct_excludes_cancelled_and_counts_gym(db: AsyncSession) -> None:
    p = await make_player(db, 1, joined_on=date(2026, 10, 1))
    q = await make_player(db, 2, "Luca", joined_on=date(2026, 10, 1))
    place = schedule.Place("Parco")
    held = []
    for i in range(8):
        s = await schedule.add_extra(db, MON + timedelta(days=i), time(20), place)
        held.append(s)
    await schedule.cancel_session(db, held[-1].id)
    for s in held[:7]:
        await attendance.toggle_admin(db, s.id, p.id, 99)
    await attendance.toggle_admin(db, held[0].id, q.id, 99)
    for d in (MON, MON + timedelta(days=1), MON + timedelta(days=2)):
        await gym.checkin(db, q.id, d)

    result = await stats.compute(db, date(2026, 11, 1), date(2026, 11, 30), date(2026, 12, 1))
    by_name = {s.player.first_name: s for s in result}
    assert by_name["Mario"].field_present == 7 and by_name["Mario"].field_pct == 1.0
    assert by_name["Luca"].gym_count == 3
    # 4 weeks counted in November, week 1 capped at 2 -> 2/8.
    assert by_name["Luca"].gym_pct == 0.25
    assert [w.player.first_name for w in stats.winners(result, field=True)] == ["Mario"]
    assert [w.player.first_name for w in stats.winners(result, field=False)] == ["Luca"]
    report = stats.format_report(result, date(2026, 11, 1), date(2026, 11, 30), "Test")
    assert "7/7 (100%)" in report and "3 (obiettivo 25%)" in report


async def test_winners_ties_and_zero(db: AsyncSession) -> None:
    a = await make_player(db, 1)
    b = await make_player(db, 2, "Luca")
    rows = [
        stats.PlayerStats(a, field_present=9, field_held=9, gym_count=0, gym_pct=None),
        stats.PlayerStats(b, field_present=9, field_held=9, gym_count=0, gym_pct=None),
    ]
    assert len(stats.winners(rows, field=True)) == 2
    assert stats.winners(rows, field=False) == []
    text = monthly_summary_text(rows, "novembre", "")
    assert "Palestra: nessun vincitore" in text and text.count("tg://user") == 2


async def test_unjoined_player_excluded(db: AsyncSession) -> None:
    await make_player(db, 1, joined_on=date(2026, 12, 15))
    assert await stats.compute(db, date(2026, 11, 1), date(2026, 11, 30), date(2026, 12, 20)) == []


async def test_late_joiner_with_attendance_included(db: AsyncSession) -> None:
    # Presences entered by an admin before the player registered still count.
    p = await make_player(db, 1, joined_on=date(2026, 12, 5))
    s = await schedule.add_extra(db, date(2026, 11, 23), time(20), schedule.Place("Parco"))
    await attendance.toggle_admin(db, s.id, p.id, 99)
    rows = await stats.compute(db, date(2026, 11, 1), date(2026, 11, 30), date(2026, 12, 20))
    assert [(r.player.id, r.field_present, r.field_held) for r in rows] == [(p.id, 1, 1)]


async def test_player_stats_one_player_and_report(db: AsyncSession) -> None:
    p = await make_player(db, 1, joined_on=date(2026, 10, 1))
    q = await make_player(db, 2, "Luca", joined_on=date(2026, 10, 1))
    coach = await make_player(db, 3, "Ada", joined_on=date(2026, 10, 1))
    coach.staff = True
    place = schedule.Place("Parco")
    sessions = [
        await schedule.add_extra(db, MON + timedelta(days=i), time(20), place) for i in range(4)
    ]
    for s in sessions[:3]:
        await attendance.toggle_admin(db, s.id, p.id, 99)
    await attendance.toggle_admin(db, sessions[0].id, q.id, 99)
    for d in (MON, MON + timedelta(days=1), MON + timedelta(days=7)):
        await gym.checkin(db, p.id, d)

    start, end, today = date(2026, 11, 1), date(2026, 11, 15), date(2026, 11, 16)
    mine = await stats.player_stats(db, p, start, end, today)
    assert mine is not None and mine.player.id == p.id
    assert (mine.field_present, mine.field_held, mine.gym_count) == (3, 4, 3)
    assert await stats.player_stats(db, coach, start, end, today) is None
    # Weeks of 02/11 (2 check-ins) and 09/11 (1): 3 of 4.
    report = stats.format_player_report(mine, start, end)
    assert "01/11/2026 – 15/11/2026" in report
    assert "3/4 allenamenti (75%)" in report and "3 check-in (obiettivo 75%)" in report
