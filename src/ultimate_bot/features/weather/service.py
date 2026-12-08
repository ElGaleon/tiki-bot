"""Open-Meteo hourly forecast (free, no API key)."""

import logging
from dataclasses import dataclass
from datetime import date, datetime, time

import httpx

from ultimate_bot.config import TZ, WEATHER_TIMEOUT_SECONDS

log = logging.getLogger(__name__)

URL = "https://api.open-meteo.com/v1/forecast"
NO_COORDS = "🌡️ previsione non disponibile: luogo senza posizione"
UNAVAILABLE = "🌡️ previsione non disponibile"


@dataclass(frozen=True)
class Forecast:
    temperature: float
    rain_probability: int | None
    code: int

    def describe(self) -> str:
        rain = f", pioggia {self.rain_probability}%" if self.rain_probability is not None else ""
        return f"{weather_emoji(self.code)} {self.temperature:.0f}°C{rain}"


def weather_emoji(code: int) -> str:
    """WMO weather code to emoji."""
    if code == 0:
        return "☀️"
    if code <= 3:
        return "⛅"
    if code in (45, 48):
        return "🌫️"
    if 51 <= code <= 57:
        return "🌦️"
    if 61 <= code <= 67 or 80 <= code <= 82:
        return "🌧️"
    if 71 <= code <= 77 or code in (85, 86):
        return "❄️"
    if code >= 95:
        return "⛈️"
    return "🌡️"


async def fetch_forecast(
    client: httpx.AsyncClient, lat: float, lon: float, when: datetime
) -> Forecast | None:
    """Forecast for the hour of `when` (Europe/Rome). None on any failure."""
    day = when.date().isoformat()
    params: dict[str, str | float] = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,precipitation_probability,weather_code",
        "timezone": "Europe/Rome",
        "start_date": day,
        "end_date": day,
    }
    try:
        response = await client.get(URL, params=params, timeout=WEATHER_TIMEOUT_SECONDS)
        response.raise_for_status()
        hourly = response.json()["hourly"]
        index = hourly["time"].index(when.strftime("%Y-%m-%dT%H:00"))
        rain = hourly["precipitation_probability"][index]
        return Forecast(
            temperature=float(hourly["temperature_2m"][index]),
            rain_probability=int(rain) if rain is not None else None,
            code=int(hourly["weather_code"][index]),
        )
    except (httpx.HTTPError, KeyError, ValueError, TypeError, IndexError):
        log.warning("Weather forecast unavailable", exc_info=True)
        return None


async def forecast_text(
    client: httpx.AsyncClient, day: date, start: time, lat: float | None, lon: float | None
) -> str:
    """Weather line for a training: the forecast at its start hour, or why there is none."""
    if lat is None or lon is None:
        return NO_COORDS
    forecast = await fetch_forecast(client, lat, lon, datetime.combine(day, start, tzinfo=TZ))
    return forecast.describe() if forecast is not None else UNAVAILABLE
