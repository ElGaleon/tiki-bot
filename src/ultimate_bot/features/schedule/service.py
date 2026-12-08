"""Field training calendar: recurring trainings, variations, extras, cancellations."""

import re
from dataclasses import dataclass
from datetime import date, time, timedelta
from urllib.parse import unquote, urlsplit

import httpx
from sqlalchemy import ColumnElement, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.config import SCHEDULE_HORIZON_DAYS
from ultimate_bot.core.timeutil import (
    WEEKDAYS_IT,
    parse_date,
    parse_day,
    parse_time,
    parse_time_range,
)
from ultimate_bot.db.models import (
    SESSION_CANCELLED,
    SESSION_SCHEDULED,
    RecurringTraining,
    Season,
)
from ultimate_bot.db.models import TrainingSession as Session

LOCATION_MAX = 100


class ScheduleError(ValueError):
    pass


@dataclass(frozen=True)
class Place:
    name: str
    lat: float | None = None
    lon: float | None = None


def parse_weekday(text: str) -> int | None:
    key = text.strip().lower()[:3]
    return WEEKDAYS_IT.index(key) if key in WEEKDAYS_IT else None


SLOT_FORMAT = "Formato: giorno HH:MM-HH:MM luogo (es. mar 20:00-22:00 Parco Nord)"
DATED_SLOT_FORMAT = "Formato: GG/MM/AAAA HH:MM-HH:MM luogo (es. 28/11/2026 20:00-22:00 Parco Nord)"
EDIT_FORMAT = "Formato: HH:MM-HH:MM [nuovo luogo] (es. 21:00-23:00 Palazzetto)"


def _parse_range(text: str, fmt: str) -> tuple[time, time]:
    """Required 'HH:MM-HH:MM'; the error tells apart a bad format and an end not after start."""
    parsed = parse_time_range(text)
    if parsed is not None:
        return parsed
    start_s, sep, end_s = text.partition("-")
    start, end = parse_time(start_s), parse_time(end_s)
    if sep and start is not None and end is not None:
        raise ScheduleError("L'orario di fine deve essere dopo l'inizio, nello stesso giorno.")
    raise ScheduleError(f"Orario non valido: serve inizio e fine. {fmt}")


def parse_slot(text: str) -> tuple[int, time, time, str]:
    """'mar 20:00-22:00 Parco Nord' -> (1, 20:00, 22:00, 'Parco Nord')."""
    parts = text.split(maxsplit=2)
    if len(parts) < 3:
        raise ScheduleError(SLOT_FORMAT)
    weekday = parse_weekday(parts[0])
    if weekday is None:
        raise ScheduleError("Giorno non valido: usa lun, mar, mer, gio, ven, sab, dom.")
    start, end = _parse_range(parts[1], SLOT_FORMAT)
    return weekday, start, end, parts[2].strip()[:LOCATION_MAX]


def parse_dated_slot(text: str) -> tuple[date, time, time, str]:
    """'28/11/2026 20:00-22:00 Parco Nord' -> (date, start, end, location)."""
    parts = text.split(maxsplit=2)
    if len(parts) < 3:
        raise ScheduleError(DATED_SLOT_FORMAT)
    day = parse_date(parts[0])
    if day is None:
        raise ScheduleError(f"Data non valida. {DATED_SLOT_FORMAT}")
    start, end = _parse_range(parts[1], DATED_SLOT_FORMAT)
    return day, start, end, parts[2].strip()[:LOCATION_MAX]


def parse_time_place(text: str) -> tuple[time, time, str | None]:
    """'21:00-23:00' or '21:00-23:00 Palazzetto' -> (start, end, optional new location)."""
    parts = text.split(maxsplit=1)
    if not parts:
        raise ScheduleError(EDIT_FORMAT)
    start, end = _parse_range(parts[0], EDIT_FORMAT)
    return start, end, (parts[1].strip()[:LOCATION_MAX] if len(parts) > 1 else None)


def parse_coords(text: str) -> tuple[float, float]:
    try:
        lat_s, lon_s = text.replace(" ", "").split(",")
        lat, lon = float(lat_s), float(lon_s)
    except ValueError as err:
        raise ScheduleError("Coordinate non valide, usa: lat,lon (es. 45.46,9.19)") from err
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ScheduleError("Coordinate fuori range.")
    return lat, lon


# --- recurring ---------------------------------------------------------------


async def add_recurring(
    session: AsyncSession,
    weekday: int,
    start: time,
    place: Place,
    today: date,
    *,
    end: time | None = None,
) -> RecurringTraining:
    rec = RecurringTraining(
        weekday=weekday,
        start_time=start,
        end_time=end,
        location_name=place.name,
        lat=place.lat,
        lon=place.lon,
    )
    session.add(rec)
    await session.flush()
    await materialize(session, today)
    return rec


async def list_recurring(session: AsyncSession) -> list[RecurringTraining]:
    result = await session.execute(
        select(RecurringTraining)
        .where(RecurringTraining.active.is_(True))
        .order_by(RecurringTraining.weekday, RecurringTraining.start_time)
    )
    return list(result.scalars())


def _pending_from(rec_id: int, today: date) -> tuple[ColumnElement[bool], ...]:
    """Future sessions of a recurrence whose poll has not been sent yet."""
    return (Session.recurring_id == rec_id, Session.date >= today, Session.poll_id.is_(None))


async def update_recurring(
    session: AsyncSession,
    rec_id: int,
    weekday: int,
    start: time,
    place: Place,
    today: date,
    *,
    end: time | None = None,
) -> RecurringTraining:
    """Change a recurrence; future sessions not individually modified follow it."""
    rec = await session.get(RecurringTraining, rec_id)
    if rec is None or not rec.active:
        raise ScheduleError("Allenamento ricorrente non trovato.")
    weekday_changed = rec.weekday != weekday
    rec.weekday, rec.start_time, rec.end_time = weekday, start, end
    rec.location_name, rec.lat, rec.lon = place.name, place.lat, place.lon
    pending = await session.execute(
        select(Session).where(*_pending_from(rec_id, today), Session.modified.is_(False))
    )
    for s in pending.scalars():
        if weekday_changed:
            await session.delete(s)
        else:
            s.start_time, s.end_time = start, end
            s.location_name, s.lat, s.lon = place.name, place.lat, place.lon
    await session.flush()
    await materialize(session, today)
    return rec


async def deactivate_recurring(session: AsyncSession, rec_id: int, today: date) -> None:
    rec = await session.get(RecurringTraining, rec_id)
    if rec is None:
        raise ScheduleError("Allenamento ricorrente non trovato.")
    rec.active = False
    await session.execute(delete(Session).where(*_pending_from(rec_id, today)))


async def materialize(
    session: AsyncSession, today: date, horizon: int = SCHEDULE_HORIZON_DAYS
) -> int:
    """Create missing sessions for active recurrences in [today, today+horizon). Idempotent."""
    recs = await list_recurring(session)
    season = await get_season(session)
    existing = await session.execute(
        select(Session.recurring_id, Session.date).where(
            Session.recurring_id.is_not(None),
            Session.date >= today,
            Session.date < today + timedelta(days=horizon),
        )
    )
    have = {(r, d) for r, d in existing.all()}
    created = 0
    for offset in range(horizon):
        day = today + timedelta(days=offset)
        if not in_season(season, day):
            continue
        for rec in recs:
            if rec.weekday == day.weekday() and (rec.id, day) not in have:
                session.add(
                    Session(
                        date=day,
                        start_time=rec.start_time,
                        end_time=rec.end_time,
                        location_name=rec.location_name,
                        lat=rec.lat,
                        lon=rec.lon,
                        recurring_id=rec.id,
                        status=SESSION_SCHEDULED,
                    )
                )
                created += 1
    await session.flush()
    return created


# --- sessions ----------------------------------------------------------------


async def sessions_on(session: AsyncSession, day: date) -> list[Session]:
    result = await session.execute(
        select(Session)
        .where(Session.date == day, Session.status == SESSION_SCHEDULED)
        .order_by(Session.start_time)
    )
    return list(result.scalars())


async def upcoming(session: AsyncSession, today: date, limit: int = 20) -> list[Session]:
    result = await session.execute(
        select(Session)
        .where(Session.date >= today, Session.status == SESSION_SCHEDULED)
        .order_by(Session.date, Session.start_time)
        .limit(limit)
    )
    return list(result.scalars())


async def recent(session: AsyncSession, today: date, days: int = 30) -> list[Session]:
    """Non-cancelled sessions from the last `days` days up to today, newest first."""
    result = await session.execute(
        select(Session)
        .where(
            Session.date <= today,
            Session.date > today - timedelta(days=days),
            Session.status == SESSION_SCHEDULED,
        )
        .order_by(Session.date.desc(), Session.start_time.desc())
    )
    return list(result.scalars())


async def add_extra(
    session: AsyncSession, day: date, start: time, place: Place, *, end: time | None = None
) -> Session:
    s = Session(
        date=day,
        start_time=start,
        end_time=end,
        location_name=place.name,
        lat=place.lat,
        lon=place.lon,
        recurring_id=None,
        status=SESSION_SCHEDULED,
    )
    session.add(s)
    await session.flush()
    return s


async def edit_session(
    session: AsyncSession,
    session_id: int,
    start: time,
    place: Place | None,
    *,
    end: time | None = None,
) -> Session:
    s = await session.get(Session, session_id)
    if s is None or s.status != SESSION_SCHEDULED:
        raise ScheduleError("Allenamento non trovato.")
    s.start_time, s.end_time = start, end
    if place is not None:
        s.location_name, s.lat, s.lon = place.name, place.lat, place.lon
    s.modified = True
    return s


async def cancel_session(session: AsyncSession, session_id: int) -> Session:
    s = await session.get(Session, session_id)
    if s is None or s.status != SESSION_SCHEDULED:
        raise ScheduleError("Allenamento non trovato.")
    s.status = SESSION_CANCELLED
    s.modified = True
    return s


# --- season ------------------------------------------------------------------

SEASON_ID = 1


async def get_season(session: AsyncSession) -> Season | None:
    return await session.get(Season, SEASON_ID)


def in_season(season: Season | None, day: date) -> bool:
    """No season set means no limit."""
    return season is None or season.start_date <= day <= season.end_date


async def set_season(session: AsyncSession, start: date, end: date, today: date) -> Season:
    """Replace the season and drop future recurring sessions outside it that have no poll."""
    if end < start:
        raise ScheduleError("La fine della stagione deve essere uguale o successiva all'inizio.")
    season = await session.merge(Season(id=SEASON_ID, start_date=start, end_date=end))
    await session.execute(
        delete(Session).where(
            Session.recurring_id.is_not(None),
            Session.date >= today,
            Session.poll_id.is_(None),
            or_(Session.date < start, Session.date > end),
        )
    )
    await session.flush()
    await materialize(session, today)
    return season


MAX_PERIOD_DAYS = 366


def season_period(season: Season | None, today: date) -> tuple[date, date]:
    """The season up to today; without a season, the last year. Start > end before the season."""
    if season is None:
        return today - timedelta(days=MAX_PERIOD_DAYS - 1), today
    return season.start_date, min(season.end_date, today)


def counting_period(season: Season | None, start: date, end: date) -> tuple[date, date] | None:
    """[start, end] clipped to the season, where attendance counts; None when outside it."""
    if season is None:
        return start, end
    first, last = max(start, season.start_date), min(end, season.end_date)
    return (first, last) if first <= last else None


# --- /allenamento lookup -------------------------------------------------------


@dataclass(frozen=True)
class Planned:
    start_time: time
    location_name: str
    lat: float | None
    lon: float | None
    cancelled: bool = False
    end_time: time | None = None


def parse_lookup_day(arg: str, today: date) -> date | None:
    """'oggi', 'domani', 'GG/MM/AA' or 'GG/MM/AAAA'; anything else is None."""
    key = arg.strip().lower()
    if key == "oggi":
        return today
    if key == "domani":
        return today + timedelta(days=1)
    return parse_day(key)


async def trainings_on(session: AsyncSession, day: date, today: date) -> list[Planned]:
    """Sessions stored for that day (cancelled included), plus recurrences not yet
    materialized for a future in-season day. A stored session wins over its recurrence."""
    result = await session.execute(select(Session).where(Session.date == day))
    stored = list(result.scalars())
    planned = [
        Planned(
            s.start_time, s.location_name, s.lat, s.lon, s.status == SESSION_CANCELLED, s.end_time
        )
        for s in stored
    ]
    if day >= today and in_season(await get_season(session), day):
        have = {s.recurring_id for s in stored}
        planned += [
            Planned(r.start_time, r.location_name, r.lat, r.lon, end_time=r.end_time)
            for r in await list_recurring(session)
            if r.weekday == day.weekday() and r.id not in have
        ]
    return sorted(planned, key=lambda p: p.start_time)


# --- Google Maps links -----------------------------------------------------------

MAPS_TIMEOUT_SECONDS = 5.0
SHORT_HOSTS = ("maps.app.goo.gl", "goo.gl")
_NUM = r"(-?\d{1,3}(?:\.\d+)?)"
_MAPS_PATTERNS = (
    re.compile(rf"!3d{_NUM}!4d{_NUM}"),  # place pin: more precise than the viewport
    re.compile(rf"[?&](?:q|query|ll|center|destination)={_NUM},\s*\+?{_NUM}"),
    re.compile(rf"@{_NUM},{_NUM}"),  # map centre
    re.compile(rf"/{_NUM},\+?{_NUM}(?:[/?]|$)"),
)
MAPS_ERROR = "Non riesco a leggere la posizione da questo link. Riprova o invia la posizione."


def _is_google_host(host: str) -> bool:
    parts = host.lower().split(".")
    if len(parts) >= 2 and parts[-2] == "google":  # google.it, www.google.com
        return True
    return len(parts) >= 3 and parts[-3] == "google" and parts[-2] in ("co", "com")  # .co.uk


def coords_from_maps_url(url: str) -> tuple[float, float] | None:
    # Decode fully: EU consent redirects carry the maps URL in an encoded ?continue=.
    text = unquote(unquote(url))
    for pattern in _MAPS_PATTERNS:
        match = pattern.search(text)
        if match:
            lat, lon = float(match.group(1)), float(match.group(2))
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                return lat, lon
    return None


async def resolve_maps_link(http: httpx.AsyncClient, text: str) -> tuple[float, float]:
    url = text.strip()
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    short = host in SHORT_HOSTS and (host != "goo.gl" or parts.path.startswith("/maps"))
    if parts.scheme != "https" or not (short or _is_google_host(host)):
        raise ScheduleError("Accetto solo link di Google Maps (https://…).")
    if short:
        try:
            # Body never read: only the final URL after redirects matters.
            async with http.stream(
                "GET", url, follow_redirects=True, timeout=MAPS_TIMEOUT_SECONDS
            ) as response:
                url = str(response.url)
        except httpx.HTTPError as err:
            raise ScheduleError(MAPS_ERROR) from err
    coords = coords_from_maps_url(url)
    if coords is None:
        raise ScheduleError(MAPS_ERROR)
    return coords
