"""Saved-item tables used by the AI assistant (Lab 1 Part B/C).

Preferences, events and event registrations now live in models.py
(Srija, Part A). This module only owns what the assistant writes:
the student's saved jobs and saved events.
"""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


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
