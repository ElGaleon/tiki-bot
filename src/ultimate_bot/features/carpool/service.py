"""Carpool for field trainings: offers, seats, passengers, ride requests. DB is the truth."""

from dataclasses import dataclass
from datetime import date, datetime, time
from enum import StrEnum

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.config import CARPOOL_OPEN_AT, TZ
from ultimate_bot.core.timeutil import fmt_time, parse_time
from ultimate_bot.db.models import (
    BY_SURNAME,
    SESSION_SCHEDULED,
    CarpoolOffer,
    CarpoolRequest,
    CarpoolRide,
    Player,
)
from ultimate_bot.db.models import TrainingSession as Session

MIN_SEATS, MAX_SEATS = 1, 8
PLACE_MAX = 100


class CarpoolError(Exception):
    """User-facing validation error (Italian message)."""


class RideResult(StrEnum):
    JOINED = "joined"
    LEFT = "left"
    FULL = "full"
    OTHER_CAR = "other_car"
    OWN_CAR = "own_car"
    GONE = "gone"  # offer withdrawn meanwhile


@dataclass(frozen=True)
class Car:
    offer: CarpoolOffer
    driver: Player
    passengers: list[Player]

    @property
    def free(self) -> int:
        return self.offer.seats - len(self.passengers)


@dataclass(frozen=True)
class Board:
    training: Session
    cars: list[Car]
    requests: list[tuple[Player, str]]  # (player, departure place)


def starts_at(training: Session) -> datetime:
    return datetime.combine(training.date, training.start_time, tzinfo=TZ)


def is_open(training: Session, at: datetime) -> bool:
    """Offers and rides are accepted only before the training starts."""
    return training.status == SESSION_SCHEDULED and at < starts_at(training)


def should_publish_now(training: Session, at: datetime) -> bool:
    """Today's message goes out from 07:00 until the training starts."""
    return training.date == at.date() and at.time() >= CARPOOL_OPEN_AT and is_open(training, at)


def validate_seats(seats: int) -> int:
    if not MIN_SEATS <= seats <= MAX_SEATS:
        raise CarpoolError(f"I posti devono essere tra {MIN_SEATS} e {MAX_SEATS}.")
    return seats


def validate_place(text: str) -> str:
    place = " ".join(text.split())
    if not 1 <= len(place) <= PLACE_MAX:
        raise CarpoolError(f"Il punto di partenza deve avere da 1 a {PLACE_MAX} caratteri.")
    return place


def parse_departure_time(text: str, start: time) -> time:
    departure = parse_time(text)
    if departure is None:
        raise CarpoolError("Orario non valido: usa il formato HH:MM, per esempio 18:15.")
    if departure >= start:
        raise CarpoolError(f"L'orario di partenza deve essere prima delle {fmt_time(start)}.")
    return departure


async def _offer_of(db: AsyncSession, session_id: int, driver_id: int) -> CarpoolOffer | None:
    result = await db.execute(
        select(CarpoolOffer).where(
            CarpoolOffer.session_id == session_id, CarpoolOffer.driver_id == driver_id
        )
    )
    return result.scalar_one_or_none()


async def _passenger_count(db: AsyncSession, offer_id: int) -> int:
    result = await db.execute(
        select(func.count()).select_from(CarpoolRide).where(CarpoolRide.offer_id == offer_id)
    )
    return result.scalar_one()


async def _passengers(db: AsyncSession, offer_id: int) -> list[Player]:
    result = await db.execute(
        select(Player)
        .join(CarpoolRide, CarpoolRide.passenger_id == Player.id)
        .where(CarpoolRide.offer_id == offer_id)
        .order_by(CarpoolRide.created_at, *BY_SURNAME)
    )
    return list(result.scalars())


async def upsert_offer(
    db: AsyncSession,
    session_id: int,
    driver_id: int,
    seats: int,
    place: str,
    departure: time,
    shower: bool = False,
) -> CarpoolOffer:
    """Create or replace the driver's offer; passengers stay on board."""
    validate_seats(seats)
    place = validate_place(place)
    offer = await _offer_of(db, session_id, driver_id)
    if offer is not None and seats < await _passenger_count(db, offer.id):
        raise CarpoolError("Hai già più passeggeri a bordo dei posti indicati.")
    # A driver cannot also be a passenger in someone else's car.
    await db.execute(
        delete(CarpoolRide).where(
            CarpoolRide.session_id == session_id, CarpoolRide.passenger_id == driver_id
        )
    )
    await _drop_request(db, session_id, driver_id)
    if offer is None:
        offer = CarpoolOffer(session_id=session_id, driver_id=driver_id)
        db.add(offer)
    offer.seats, offer.departure_place, offer.departure_time = seats, place, departure
    offer.shower_after = shower
    await db.flush()
    return offer


async def toggle_ride(db: AsyncSession, offer_id: int, passenger_id: int) -> RideResult:
    offer = await db.get(CarpoolOffer, offer_id)
    if offer is None:
        return RideResult.GONE
    if offer.driver_id == passenger_id:
        return RideResult.OWN_CAR
    ride = await db.get(CarpoolRide, (offer.session_id, passenger_id))
    if ride is not None:
        if ride.offer_id != offer_id:
            return RideResult.OTHER_CAR
        await db.delete(ride)
        await db.flush()
        return RideResult.LEFT
    if await _offer_of(db, offer.session_id, passenger_id) is not None:
        return RideResult.OWN_CAR  # drivers ride in their own car
    # Count and insert in the same transaction; the caller commits.
    if await _passenger_count(db, offer_id) >= offer.seats:
        return RideResult.FULL
    db.add(CarpoolRide(session_id=offer.session_id, passenger_id=passenger_id, offer_id=offer_id))
    await _drop_request(db, offer.session_id, passenger_id)  # found a ride
    await db.flush()
    return RideResult.JOINED


async def _drop_request(db: AsyncSession, session_id: int, player_id: int) -> bool:
    request = await db.get(CarpoolRequest, (session_id, player_id))
    if request is None:
        return False
    await db.delete(request)
    return True


async def upsert_request(
    db: AsyncSession, session_id: int, player_id: int, place: str
) -> CarpoolRequest:
    """Create or update the player's ride request; only for players without a car."""
    place = validate_place(place)
    if await _offer_of(db, session_id, player_id) is not None:
        raise CarpoolError("Offri già un passaggio: non puoi anche cercarlo.")
    if await db.get(CarpoolRide, (session_id, player_id)) is not None:
        raise CarpoolError("Sei già a bordo di un'auto.")
    request = await db.get(CarpoolRequest, (session_id, player_id))
    if request is None:
        request = CarpoolRequest(session_id=session_id, player_id=player_id)
        db.add(request)
    request.place = place
    await db.flush()
    return request


async def withdraw_request(db: AsyncSession, session_id: int, player_id: int) -> bool:
    removed = await _drop_request(db, session_id, player_id)
    await db.flush()
    return removed


async def withdraw(db: AsyncSession, session_id: int, driver_id: int) -> list[Player] | None:
    """Delete the driver's offer. Returns the passengers to notify, None if there was none."""
    offer = await _offer_of(db, session_id, driver_id)
    if offer is None:
        return None
    passengers = await _passengers(db, offer.id)
    await db.execute(delete(CarpoolRide).where(CarpoolRide.offer_id == offer.id))
    await db.delete(offer)
    await db.flush()
    return passengers


async def release_absent(db: AsyncSession, session_id: int, player_id: int) -> list[Player] | None:
    """An absent player leaves their car or request; an absent driver withdraws the offer.

    Returns the passengers to notify when an offer was withdrawn, otherwise None.
    """
    await db.execute(
        delete(CarpoolRide).where(
            CarpoolRide.session_id == session_id, CarpoolRide.passenger_id == player_id
        )
    )
    await _drop_request(db, session_id, player_id)
    await db.flush()
    return await withdraw(db, session_id, player_id)


async def clear_session(db: AsyncSession, session_id: int) -> None:
    await db.execute(delete(CarpoolRide).where(CarpoolRide.session_id == session_id))
    await db.execute(delete(CarpoolRequest).where(CarpoolRequest.session_id == session_id))
    await db.execute(delete(CarpoolOffer).where(CarpoolOffer.session_id == session_id))
    await db.flush()


async def board(db: AsyncSession, training: Session) -> Board:
    result = await db.execute(
        select(CarpoolOffer, Player)
        .join(Player, Player.id == CarpoolOffer.driver_id)
        .where(CarpoolOffer.session_id == training.id)
        .order_by(CarpoolOffer.departure_time, CarpoolOffer.created_at, CarpoolOffer.id)
    )
    cars = [Car(offer, driver, await _passengers(db, offer.id)) for offer, driver in result.all()]
    requests = await db.execute(
        select(Player, CarpoolRequest.place)
        .join(CarpoolRequest, CarpoolRequest.player_id == Player.id)
        .where(CarpoolRequest.session_id == training.id)
        .order_by(CarpoolRequest.created_at, *BY_SURNAME)
    )
    return Board(training, cars, [(p, place) for p, place in requests.all()])


async def needing_message(db: AsyncSession, day: date) -> list[Session]:
    result = await db.execute(
        select(Session)
        .where(
            Session.date == day,
            Session.status == SESSION_SCHEDULED,
            Session.carpool_message_id.is_(None),
        )
        .order_by(Session.start_time)
    )
    return list(result.scalars())


async def published_on(db: AsyncSession, day: date) -> list[Session]:
    """Today's sessions that already have a carpool message (any status)."""
    result = await db.execute(
        select(Session)
        .where(Session.date == day, Session.carpool_message_id.is_not(None))
        .order_by(Session.start_time)
    )
    return list(result.scalars())
