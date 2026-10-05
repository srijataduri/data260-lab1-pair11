from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    college_name: Mapped[str] = mapped_column(String(200), nullable=False)
    city: Mapped[str | None] = mapped_column(String(80), index=True)
    state: Mapped[str | None] = mapped_column(String(80))
    country: Mapped[str | None] = mapped_column(
        String(80), default="United States"
    )
    career_objective: Mapped[str | None] = mapped_column(Text)
    degree: Mapped[str | None] = mapped_column(String(120))
    major: Mapped[str | None] = mapped_column(String(120), index=True)
    graduation_year: Mapped[int | None] = mapped_column(Integer)
    cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    experience: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(String(40))
    skillset: Mapped[str | None] = mapped_column(Text)
    profile_picture_url: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    contact_information: Mapped[str | None] = mapped_column(String(500))
    profile_picture_url: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    posting_date: Mapped[date] = mapped_column(Date, nullable=False)
    deadline: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    salary: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    skills: Mapped[str | None] = mapped_column(Text)
    is_remote: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class Application(Base):
    __tablename__ = "applications"

    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "job_id",
            name="uq_student_job_application",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), nullable=False, index=True
    )
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id"), nullable=False, index=True
    )
    resume_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default="Pending", nullable=False, index=True
    )
    applied_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    class Event(Base):
        __tablename__ = "events"

        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        company_id: Mapped[int] = mapped_column(
            ForeignKey("companies.id"), nullable=False, index=True
        )
        name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
        description: Mapped[str] = mapped_column(Text, nullable=False)
        event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
        event_time: Mapped[str] = mapped_column(String(20), nullable=False)
        location: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
        eligibility: Mapped[str | None] = mapped_column(String(200))
    
    class EventRegistration(Base):
        __tablename__ = "event_registrations"

        __table_args__ = (
            UniqueConstraint(
                "student_id",
                "event_id",
                name="uq_student_event_registration",
            ),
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

    class StudentPreference(Base):
        __tablename__ = "student_preferences"

        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        student_id: Mapped[int] = mapped_column(
            ForeignKey("students.id"), unique=True, nullable=False
        )
        preferred_cities: Mapped[str | None] = mapped_column(Text)
        preferred_categories: Mapped[str | None] = mapped_column(Text)
        preferred_skills: Mapped[str | None] = mapped_column(Text)
        minimum_salary: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))