"""Europe/Rome time helpers and calendar rules."""

import calendar
from datetime import UTC, date, datetime, time, timedelta

from ultimate_bot.config import TZ


def now() -> datetime:
    return datetime.now(TZ)


def today() -> date:
    return now().date()


def to_rome(dt: datetime) -> datetime:
    return dt.astimezone(TZ)


def utcnow_naive() -> datetime:
    """Naive UTC timestamp for DB audit columns (SQLite stores no tz)."""
    return datetime.now(UTC).replace(tzinfo=None)


def parse_date(text: str) -> date | None:
    try:
        return datetime.strptime(text.strip(), "%d/%m/%Y").date()
    except ValueError:
        return None


def parse_day(text: str) -> date | None:
    """'GG/MM/AAAA' or 'GG/MM/AA'; None if malformed or nonexistent."""
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            continue
    return None


def parse_time(text: str) -> time | None:
    try:
        return datetime.strptime(text.strip(), "%H:%M").time()
    except ValueError:
        return None


def parse_time_range(text: str) -> tuple[time, time] | None:
    """'20:00-22:00' -> (20:00, 22:00). None if malformed or the end is not after the start."""
    start_s, sep, end_s = text.strip().partition("-")
    if not sep:
        return None
    start, end = parse_time(start_s), parse_time(end_s)
    if start is None or end is None or end <= start:
        return None
    return start, end


def fmt_time_range(start: time, end: time | None) -> str:
    return f"{fmt_time(start)}–{fmt_time(end)}" if end is not None else fmt_time(start)


def fmt_date(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def fmt_time(t: time) -> str:
    return t.strftime("%H:%M")


def week_monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def iso_weeks(start: date, end: date) -> list[date]:
    """Mondays of the ISO weeks whose Thursday is in [start, end] (no split weeks)."""
    monday = week_monday(start)
    if monday + timedelta(days=3) < start:
        monday += timedelta(days=7)
    weeks: list[date] = []
    while monday + timedelta(days=3) <= end:
        weeks.append(monday)
        monday += timedelta(days=7)
    return weeks


def counted_weeks(start: date, end: date, today_: date) -> list[date]:
    """Mondays of ISO weeks counted for gym percentages, the same for every player.

    A week counts when it is an ISO week of [start, end] and it has already ended
    (Sunday before today).
    """
    return [monday for monday in iso_weeks(start, end) if monday + timedelta(days=6) < today_]


def is_birthday(birthdate: date, today_: date) -> bool:
    if (birthdate.month, birthdate.day) == (today_.month, today_.day):
        return True
    # Feb 29 birthdays are celebrated on Feb 28 in non-leap years.
    return (
        (birthdate.month, birthdate.day) == (2, 29)
        and (today_.month, today_.day) == (2, 28)
        and not calendar.isleap(today_.year)
    )


def month_bounds(d: date) -> tuple[date, date]:
    last_day = calendar.monthrange(d.year, d.month)[1]
    return d.replace(day=1), d.replace(day=last_day)


def previous_month(d: date) -> tuple[date, date]:
    return month_bounds(d.replace(day=1) - timedelta(days=1))


def age_on(birthdate: date, on: date) -> int:
    return on.year - birthdate.year - ((on.month, on.day) < (birthdate.month, birthdate.day))


MONTHS_IT = [
    "gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno",
    "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre",
]  # fmt: skip
WEEKDAYS_IT = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
