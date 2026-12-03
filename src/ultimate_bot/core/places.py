"""HTML for training places."""

from html import escape


def maps_url(lat: float, lon: float) -> str:
    return f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"


def place_link(name: str, lat: float | None, lon: float | None) -> str:
    """Escaped place name, linked to Google Maps when the coordinates are known."""
    place = escape(name)
    if lat is None or lon is None:
        return place
    return f'<a href="{maps_url(lat, lon)}">{place}</a>'
