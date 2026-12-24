from datetime import date, datetime, time

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class Staff(Base):
    __tablename__ = "staff"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    role: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(default=True)


class Site(Base):
    __tablename__ = "sites"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    state: Mapped[str] = mapped_column(String(100), default="")
    zip: Mapped[str] = mapped_column(String(20), default="")
    city: Mapped[str] = mapped_column(String(100), default="")
    address: Mapped[str] = mapped_column(String(400), default="")
    time_zone: Mapped[str] = mapped_column(String(100), default="America/Los_Angeles")
    is_active: Mapped[bool] = mapped_column(default=True)
    demo_dataset: Mapped[str | None] = mapped_column(String(80), index=True)
    __table_args__ = (
        Index(
            "ux_sites_demo_name",
            "demo_dataset",
            "name",
            unique=True,
            mssql_where=text("demo_dataset IS NOT NULL"),
            sqlite_where=text("demo_dataset IS NOT NULL"),
        ),
    )


class SiteManager(Base):
    __tablename__ = "sites_managers"
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), primary_key=True)
    manager_id: Mapped[int] = mapped_column(ForeignKey("staff.id"), primary_key=True)


class SiteSchedule(Base):
    __tablename__ = "site_schedule"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    day_of_week: Mapped[int]
    start_at: Mapped[time]
    end_at: Mapped[time]
    __table_args__ = (UniqueConstraint("site_id", "day_of_week"),)


class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), unique=True)
    name: Mapped[str] = mapped_column(String(200))


class Visitor(Base):
    __tablename__ = "registered_visitors"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(254))
    is_active: Mapped[bool] = mapped_column(default=True)


class CheckinSession(Base):
    __tablename__ = "checkin_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    day: Mapped[date]
    token: Mapped[str] = mapped_column(String(100), unique=True)
    active: Mapped[bool] = mapped_column(default=True)
    __table_args__ = (UniqueConstraint("site_id", "day"),)


class Visit(Base):
    __tablename__ = "visits"
    id: Mapped[int] = mapped_column(primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime)
    visitor_id: Mapped[int] = mapped_column(ForeignKey("registered_visitors.id"), index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("checkin_sessions.id"), index=True)
    __table_args__ = (UniqueConstraint("visitor_id", "session_id"),)


class Otp(Base):
    __tablename__ = "otp_codes"
    email: Mapped[str] = mapped_column(String(254), primary_key=True)
    digest: Mapped[str] = mapped_column(String(128))
    salt: Mapped[str] = mapped_column(String(100))
    expires_at: Mapped[datetime]
    created_at: Mapped[datetime]
    attempts: Mapped[int] = mapped_column(default=0)
    used: Mapped[bool] = mapped_column(default=False)


class LoginSession(Base):
    __tablename__ = "login_sessions"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff.id"))
    expires_at: Mapped[datetime]


class SchemaVersion(Base):
    __tablename__ = "schema_version"
    version: Mapped[int] = mapped_column(primary_key=True)
