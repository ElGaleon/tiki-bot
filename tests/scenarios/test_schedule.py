import httpx

from tests.scenarios.coverage import covers
from tests.scenarios.world import World

SCHEDULE = "field-training-schedule"


def _forecast(request: httpx.Request) -> httpx.Response:
    day = request.url.params["start_date"]
    return httpx.Response(
        200,
        json={
            "hourly": {
                "time": [f"{day}T{h:02d}:00" for h in range(24)],
                "temperature_2m": [8.0] * 24,
                "precipitation_probability": [70] * 24,
                "weather_code": [61] * 24,
            }
        },
    )


@covers(SCHEDULE, "Variazione di un singolo allenamento", "Variazione a sondaggio aperto")
async def test_edit_during_poll_sends_new_forecast(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Borgonuovo")
    await world.open_day(world.clock.current.date())
    world.at("2026-11-26 10:00")
    world.http_handler = _forecast

    await world.edit_session("26/11", "20:30-22:30 Sasso Marconi", place="44.4,11.26")

    notice = world.topic("campo")[-1].text
    assert "Variazione" in notice and "Sasso Marconi" in notice
    assert "🌧️ 8°C, pioggia 70%" in notice
