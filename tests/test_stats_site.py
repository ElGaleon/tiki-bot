from datetime import date

from ultimate_bot.core.timeutil import iso_weeks
from ultimate_bot.dashboard.__main__ import streamlit_env
from ultimate_bot.dashboard.data import gym_cell
from ultimate_bot.features.stats.handlers import site_link
from ultimate_bot.features.stats.service import gym_slots, weekly_totals


def test_weekly_totals_fill_empty_weeks() -> None:
    dates = [date(2026, 11, 2), date(2026, 11, 4), date(2026, 11, 18)]
    assert weekly_totals(dates, date(2026, 11, 1), date(2026, 11, 20)) == [
        (date(2026, 10, 26), 0),
        (date(2026, 11, 2), 2),
        (date(2026, 11, 9), 0),
        (date(2026, 11, 16), 1),
    ]


def test_site_link() -> None:
    assert site_link("https://s.example/", "tok") == "https://s.example/s/tok/"
    assert site_link(None, "tok") is None and site_link("https://s.example", None) is None


def test_gym_slots_and_iso_weeks() -> None:
    days = [date(2026, 12, 5), date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 8)]
    slots = gym_slots(days)
    assert slots == {
        date(2026, 11, 30): [date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 5)],
        date(2026, 12, 7): [date(2026, 12, 8)],
    }
    week = slots[date(2026, 11, 30)]
    assert [gym_cell(week, 0), gym_cell(week, 1), gym_cell([], 0)] == ["gio 3", "ven 4 +1", ""]
    # December 2026: week of Mon 30/11 counts (Thursday 3/12), week of Mon 28/12 too (Thu 31/12).
    weeks = iso_weeks(date(2026, 12, 1), date(2026, 12, 31))
    assert weeks[0] == date(2026, 11, 30) and weeks[-1] == date(2026, 12, 28)
    assert iso_weeks(date(2026, 11, 1), date(2026, 11, 30))[-1] == date(2026, 11, 23)


def test_streamlit_env_hides_token_from_argv_and_hardens_client() -> None:
    env = streamlit_env("tok")
    assert env["STREAMLIT_SERVER_BASE_URL_PATH"] == "s/tok"
    assert env["STREAMLIT_CLIENT_SHOW_ERROR_DETAILS"] == "none"
    assert env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] == "false"
