"""ORM models. The DB is the single source of truth for attendance."""

from datetime import date, datetime, time

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from ultimate_bot.db.base import Base

SESSION_SCHEDULED = "scheduled"
SESSION_CANCELLED = "cancelled"
SOURCE_POLL = "poll"
SOURCE_ADMIN = "admin"
SOURCE_PHOTO = "photo"


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    first_name: Mapped[str] = mapped_column(String(50))
    last_name: Mapped[str] = mapped_column(String(50), default="")
    # Lowercase Telegram username without "@", to resolve @mentions in gym captions.
    username: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=True, index=True)
    birthdate: Mapped[date | None] = mapped_column(Date, nullable=True)
    registered: Mapped[bool] = mapped_column(Boolean, default=False)
    # Coach and staff vote in polls but stay out of attendance stats.
    staff: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # Polls closed without an answer since the last pastry penalty (0..MISSED_VOTES_LIMIT-1).
    missed_votes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # First day the bot knew this player; stats percentages start here.
    joined_on: Mapped[date] = mapped_column(Date)

    @property
    def full_name(self) -> str:
        """Cognome Nome: the team lists players by surname."""
        return f"{self.last_name} {self.first_name}".strip()

    @property
    def sort_key(self) -> tuple[str, str]:
        """Python twin of BY_SURNAME."""
        return (self.last_name.casefold(), self.first_name.casefold())


# Players are always listed alphabetically by surname, then first name.
BY_SURNAME = (func.lower(Player.last_name), func.lower(Player.first_name))


class Topic(Base):
    __tablename__ = "topics"

    key: Mapped[str] = mapped_column(String(20), primary_key=True)
    # None = the forum's built-in "General" topic, which has no thread id.
    thread_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Season(Base):
    """At most one row (id=1): recurring trainings are planned only inside it."""

    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)


class RecurringTraining(Base):
    __tablename__ = "recurring_trainings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    weekday: Mapped[int] = mapped_column(Integer)  # 0 = Monday
    start_time: Mapped[time] = mapped_column(Time)
    # None for trainings saved before end times existed.
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    location_name: Mapped[str] = mapped_column(String(100))
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class TrainingSession(Base):
    __tablename__ = "training_sessions"
    __table_args__ = (UniqueConstraint("recurring_id", "date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    start_time: Mapped[time] = mapped_column(Time)
    # None for trainings saved before end times existed.
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    location_name: Mapped[str] = mapped_column(String(100))
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    recurring_id: Mapped[int | None] = mapped_column(
        ForeignKey("recurring_trainings.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default=SESSION_SCHEDULED)
    modified: Mapped[bool] = mapped_column(Boolean, default=False)
    poll_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    poll_message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    poll_closed: Mapped[bool] = mapped_column(Boolean, default=False)
    carpool_message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class FieldAttendance(Base):
    __tablename__ = "field_attendance"

    session_id: Mapped[int] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), primary_key=True
    )
    present: Mapped[bool] = mapped_column(Boolean)
    source: Mapped[str] = mapped_column(String(10))
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class GymCheckin(Base):
    __tablename__ = "gym_checkins"

    # Composite PK enforces "max one gym session per player per day".
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(10))


class PastryDuty(Base):
    __tablename__ = "pastry_duty"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"))
    reason: Mapped[str] = mapped_column(String(100))
    created_on: Mapped[date] = mapped_column(Date)
    created_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    done_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CarpoolOffer(Base):
    __tablename__ = "carpool_offers"
    __table_args__ = (UniqueConstraint("session_id", "driver_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), index=True
    )
    driver_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"))
    seats: Mapped[int] = mapped_column(Integer)
    departure_place: Mapped[str] = mapped_column(String(100))
    departure_time: Mapped[time] = mapped_column(Time)
    # Showering after training delays the way back; passengers want to know.
    shower_after: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class CarpoolRequest(Base):
    """A player looking for a ride; removed once they board a car or offer one."""

    __tablename__ = "carpool_requests"

    session_id: Mapped[int] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), primary_key=True
    )
    place: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class CarpoolRide(Base):
    __tablename__ = "carpool_rides"

    # PK on (session, passenger) enforces "one car per passenger per training".
    session_id: Mapped[int] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    passenger_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), primary_key=True
    )
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("carpool_offers.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class GymPlan(Base):
    """Uploaded gym plans; the newest row is the current one, older rows are history."""

    __tablename__ = "gym_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Telegram file id: the bot re-sends the file without storing it.
    file_id: Mapped[str] = mapped_column(String(255))
    file_name: Mapped[str] = mapped_column(String(255))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    uploaded_by: Mapped[int] = mapped_column(BigInteger)


class EquipmentDuty(Base):
    __tablename__ = "equipment_duties"

    session_id: Mapped[int] = mapped_column(
        ForeignKey("training_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), primary_key=True
    )
    # Added by an admin after the poll closed: kept by /responsabili, on top of the picked ones.
    extra: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


MATCH_TRAINING = "training"
MATCH_TOURNAMENT = "tournament"
MATCH_FRIENDLY = "friendly"
LINE_OFFENSE = "O"
LINE_DEFENSE = "D"
# Trainings are scrimmages: light shirts against dark shirts.
TEAM_LIGHT = "light"
TEAM_DARK = "dark"


class Match(Base):
    """A training scrimmage, tournament game or friendly, recorded point by point."""

    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    date: Mapped[date] = mapped_column(Date, index=True)
    tournament: Mapped[str | None] = mapped_column(String(50), nullable=True)
    opponent: Mapped[str | None] = mapped_column(String(50), nullable=True)
    finished: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # Sheet name for matches imported from the spreadsheet: a re-import replaces the row.
    source_key: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    # Uuid from the Mini App: a create retried after a lost response returns the same match.
    client_id: Mapped[str | None] = mapped_column(String(36), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class MatchPlayer(Base):
    """A player present at a match: the denominator of per-match averages."""

    __tablename__ = "match_players"

    match_id: Mapped[int] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"), primary_key=True
    )
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), primary_key=True
    )
    team: Mapped[str | None] = mapped_column(String(5), nullable=True)  # trainings only


class MatchPoint(Base):
    __tablename__ = "match_points"
    __table_args__ = (UniqueConstraint("match_id", "number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)  # from 1
    # None when unknown, as in trainings imported from the spreadsheet.
    line: Mapped[str | None] = mapped_column(String(1), nullable=True)
    puller_id: Mapped[int | None] = mapped_column(
        ForeignKey("players.id", ondelete="SET NULL"), nullable=True
    )
    hang_time: Mapped[float | None] = mapped_column(Float, nullable=True)  # seconds


class PointPlayer(Base):
    """A player on the line for a point."""

    __tablename__ = "point_players"

    point_id: Mapped[int] = mapped_column(
        ForeignKey("match_points.id", ondelete="CASCADE"), primary_key=True
    )
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), primary_key=True
    )


class PointEvent(Base):
    """One stat code for a player in a point; own id because codes repeat (D,S,S)."""

    __tablename__ = "point_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    point_id: Mapped[int] = mapped_column(
        ForeignKey("match_points.id", ondelete="CASCADE"), index=True
    )
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(2))
