from datetime import date

from ultimate_bot.core.timeutil import iso_weeks
from ultimate_bot.dashboard.__main__ import streamlit_env
from ultimate_bot.features.stats.handlers import site_link


def test_site_link() -> None:
    assert site_link("https://s.example/", "tok") == "https://s.example/s/tok/"
    assert site_link(None, "tok") is None and site_link("https://s.example", None) is None


def test_iso_weeks_need_thursday_in_range() -> None:
    # December 2026: week of Mon 30/11 counts (Thursday 3/12), week of Mon 28/12 too (Thu 31/12).
    weeks = iso_weeks(date(2026, 12, 1), date(2026, 12, 31))
    assert weeks[0] == date(2026, 11, 30) and weeks[-1] == date(2026, 12, 28)
    assert iso_weeks(date(2026, 11, 1), date(2026, 11, 30))[-1] == date(2026, 11, 23)


def test_streamlit_env_hides_token_from_argv_and_hardens_client() -> None:
    env = streamlit_env("tok")
    assert env["STREAMLIT_SERVER_BASE_URL_PATH"] == "s/tok"
    assert env["STREAMLIT_CLIENT_SHOW_ERROR_DETAILS"] == "none"
    assert env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] == "false"
