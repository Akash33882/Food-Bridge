import os
import time
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, LargeBinary, String, Text, UniqueConstraint, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
DATA = Path(os.environ["FOODBRIDGE_DATA"]).resolve() if "FOODBRIDGE_DATA" in os.environ else ROOT / "backend" / "data"


def now():
    return int(time.time())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(12), index=True)
    name: Mapped[str] = mapped_column(String(100))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[int] = mapped_column(default=now)


class Donor(Base):
    __tablename__ = "donor_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    donor_type: Mapped[str] = mapped_column(String(40), default="Household")
    locality: Mapped[str] = mapped_column(String(100), default="")


class NGO(Base):
    __tablename__ = "ngo_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    verification: Mapped[str] = mapped_column(String(12), default="PENDING", index=True)
    locality: Mapped[str] = mapped_column(String(100), default="")
    lat: Mapped[float] = mapped_column(Float, default=12.3052)
    lon: Mapped[float] = mapped_column(Float, default=76.6551)
    capacity: Mapped[int] = mapped_column(default=100)
    radius: Mapped[float] = mapped_column(Float, default=15)
    categories: Mapped[str] = mapped_column(String(120), default="Prepared meals,Produce,Bakery,Packaged")
    available: Mapped[bool] = mapped_column(Boolean, default=True)


class Donation(Base):
    __tablename__ = "donations"
    __table_args__ = (Index("ix_donation_status_deadline", "status", "deadline"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    donor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    ngo_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(15), default="AVAILABLE")
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(30))
    vegetarian: Mapped[bool] = mapped_column(Boolean)
    weight: Mapped[float] = mapped_column(Float)
    servings: Mapped[int] = mapped_column(Integer)
    locality: Mapped[str] = mapped_column(String(100))
    address: Mapped[str] = mapped_column(String(240))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    deadline: Mapped[int]
    created_at: Mapped[int] = mapped_column(default=now)
    completed_at: Mapped[int | None]
    photo: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)


class Safety(Base):
    __tablename__ = "food_safety_declarations"
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), primary_key=True)
    prepared_at: Mapped[int]
    storage: Mapped[str] = mapped_column(String(120))
    allergens: Mapped[str] = mapped_column(String(240))
    packaged: Mapped[bool]
    declared: Mapped[bool]


class Activity(Base):
    __tablename__ = "activity_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    donation_id: Mapped[int | None] = mapped_column(ForeignKey("donations.id"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(40))
    detail: Mapped[str] = mapped_column(String(250), default="")
    created_at: Mapped[int] = mapped_column(default=now)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "donation_id", "kind"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"))
    kind: Mapped[str] = mapped_column(String(32))
    message: Mapped[str] = mapped_column(String(250))
    read: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[int] = mapped_column(default=now)


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), index=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(String(500))
    resolution: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[int] = mapped_column(default=now)
    resolved_at: Mapped[int | None]


def make_engine(url):
    sqlite = url.startswith("sqlite")
    engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 15} if sqlite else {})
    if sqlite:
        @event.listens_for(engine, "connect")
        def configure(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
    return engine


DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{DATA / 'foodbridge.db'}"
engine = make_engine(DATABASE_URL)
Session = sessionmaker(engine, expire_on_commit=False)


def init_db(bind=engine):
    if bind is engine and not os.getenv("DATABASE_URL"):
        DATA.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind)
