"""The one layout for training lines: time, place and weather, one per line."""

from datetime import time

from ultimate_bot.core.places import place_link
from ultimate_bot.core.timeutil import fmt_time_range

CANCELLED = "❌ annullato"


def training_lines(
    start: time,
    end: time | None,
    place_name: str,
    lat: float | None,
    lon: float | None,
    weather: str,
    cancelled: bool = False,
) -> list[str]:
    """Time, place (Maps link with coords) and weather lines; `weather` is ignored if cancelled."""
    when = f"🕗 {fmt_time_range(start, end)}"
    where = f"📍 {place_link(place_name, lat, lon)}"
    if cancelled:
        return [f"<s>{when}</s>", f"<s>{where}</s>", CANCELLED]
    return [when, where, weather]
