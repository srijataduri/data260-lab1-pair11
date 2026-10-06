"""Tables used by the AI assistant (Lab 1 Part B/C).

Kept separate from models.py so Part A (Srija) and Part B/C (Xu) do not
collide in git. Imports the same Base, so backend/create_tables.py creates
these too.

EVENTS NOTE: events / event_registrations belong to Part A. They live here
only until Srija adds them to models.py. The moment she does, delete the
Event and EventRegistration classes below -- declaring the same
__tablename__ twice breaks Base.metadata.create_all.
"""

from datetime import date, datetime, time

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class StudentPreference(Base):
    """What a student told us they want. Served by get_student_preferences."""

    __tablename__ = "student_preferences"
    __table_args__ = (
        UniqueConstraint("student_id", name="uq_student_preference"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), nullable=False, index=True
    )
    # Comma-separated values, same convention as jobs.skills.
    preferred_categories: Mapped[str | None] = mapped_column(String(200))
    preferred_cities: Mapped[str | None] = mapped_column(String(200))
    preferred_skills: Mapped[str | None] = mapped_column(Text)
    event_interests: Mapped[str | None] = mapped_column(String(200))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class Event(Base):
    """Company-posted career event. TEMPORARY -- see EVENTS NOTE above."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    event_time: Mapped[time | None] = mapped_column(Time)
    location: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    # Free text shown in the UI (and the Part C injection target).
    eligibility: Mapped[str | None] = mapped_column(Text)
    # Comma-separated majors, so search_events can filter deterministically.
    eligibility_majors: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class EventRegistration(Base):
    """TEMPORARY -- see EVENTS NOTE above."""

    __tablename__ = "event_registrations"
    __table_args__ = (
        UniqueConstraint("student_id", "event_id", name="uq_student_event"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), nullable=False, index=True
    )
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id"), nullable=False, index=True
    )
    registered_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class SavedJob(Base):
    """Written by save_job_or_event. State-changing -> gated by Part C."""

    __tablename__ = "saved_jobs"
    __table_args__ = (
        UniqueConstraint("student_id", "job_id", name="uq_saved_job"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), nullable=False, index=True
    )
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id"), nullable=False, index=True
    )
    saved_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class SavedEvent(Base):
    """Written by save_job_or_event. State-changing -> gated by Part C."""

    __tablename__ = "saved_events"
    __table_args__ = (
        UniqueConstraint("student_id", "event_id", name="uq_saved_event"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), nullable=False, index=True
    )
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id"), nullable=False, index=True
    )
    saved_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
