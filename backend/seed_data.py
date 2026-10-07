from datetime import date, timedelta
from decimal import Decimal
from random import Random

from sqlalchemy import func, select

from .app.database import SessionLocal
from .app.models import (
    Application,
    Company,
    Event,
    Job,
    Student,
    StudentPreference,
)
from .app.security import hash_password


TARGET_STUDENTS = 200
TARGET_COMPANIES = 50
TARGET_JOBS = 300
TARGET_APPLICATIONS = 1500
TARGET_EVENTS = 100

CITIES = ["Santa Clara", "Sunnyvale", "Cupertino"]
CATEGORIES = ["Data Science", "Software Engineering", "Analytics", "Marketing"]
SKILLS = ["Python, SQL", "Python, Machine Learning", "JavaScript, React", "SQL, Tableau"]


def seed_data() -> None:
    rng = Random(11)
    db = SessionLocal()

    try:
        students = list(db.scalars(select(Student)).all())
        companies = list(db.scalars(select(Company)).all())

        student_password_hash = hash_password("StudentPass123")
        company_password_hash = hash_password("CompanyPass123")

        for number in range(len(students) + 1, TARGET_STUDENTS + 1):
            students.append(
                Student(
                    name=f"Student {number}",
                    email=f"student{number:04d}@pair11.test",
                    password_hash=student_password_hash,
                    college_name="San Jose State University",
                    city=rng.choice(CITIES),
                    state="California",
                    country="United States",
                    major="Data Analytics",
                    graduation_year=2027,
                    cgpa=Decimal("3.50"),
                    skillset="Python, SQL, Machine Learning",
                )
            )

        for number in range(len(companies) + 1, TARGET_COMPANIES + 1):
            companies.append(
                Company(
                    name=f"Company {number}",
                    email=f"company{number:04d}@pair11.test",
                    password_hash=company_password_hash,
                    location=rng.choice(CITIES),
                    description=f"Technology company {number}",
                    contact_information=f"hr{number:04d}@pair11.test",
                )
            )

        db.add_all(students)
        db.add_all(companies)
        db.flush()

        jobs = list(db.scalars(select(Job)).all())
        today = date.today()

        for number in range(len(jobs) + 1, TARGET_JOBS + 1):
            company = companies[(number - 1) % len(companies)]
            posting_date = today - timedelta(days=rng.randint(1, 120))

            jobs.append(
                Job(
                    company_id=company.id,
                    title=f"Data Analyst Position {number}",
                    posting_date=posting_date,
                    deadline=today + timedelta(days=rng.randint(7, 90)),
                    location=rng.choice(CITIES),
                    salary=Decimal(str(rng.choice([65000, 75000, 85000, 95000]))),
                    description="Analyze data and create useful business insights.",
                    category=rng.choice(CATEGORIES),
                    skills=rng.choice(SKILLS),
                    is_remote=rng.choice([True, False]),
                )
            )

        db.add_all(jobs)
        db.flush()

        existing_applications = list(
            db.scalars(select(Application)).all()
        )
        existing_pairs = {
            (application.student_id, application.job_id)
            for application in existing_applications
        }

        pairs = [
            (student.id, job.id)
            for student in students
            for job in jobs
            if (student.id, job.id) not in existing_pairs
        ]
        rng.shuffle(pairs)

        applications_needed = max(
            0,
            TARGET_APPLICATIONS - len(existing_applications),
        )

        for student_id, job_id in pairs[:applications_needed]:
            db.add(
                Application(
                    student_id=student_id,
                    job_id=job_id,
                    resume_path=f"resumes/student_{student_id}.pdf",
                    status=rng.choice(["Pending", "Reviewed", "Accepted", "Rejected"]),
                )
            )

        events = list(db.scalars(select(Event)).all())

        for number in range(len(events) + 1, TARGET_EVENTS + 1):
            company = companies[(number - 1) % len(companies)]

            events.append(
                Event(
                    company_id=company.id,
                    name=f"Career Event {number}",
                    description="Career and networking event for students.",
                    event_date=today + timedelta(days=rng.randint(1, 120)),
                    event_time="10:00 AM",
                    location=rng.choice(CITIES),
                    eligibility="Students interested in technology careers",
                )
            )

        db.add_all(events)
        db.flush()

        existing_preference_students = set(
            db.scalars(
                select(StudentPreference.student_id)
            ).all()
        )

        for student in students:
            if student.id not in existing_preference_students:
                db.add(
                    StudentPreference(
                        student_id=student.id,
                        preferred_cities=", ".join(CITIES),
                        preferred_categories="Data Science, Analytics",
                        preferred_skills="Python, SQL",
                        minimum_salary=Decimal("65000"),
                    )
                )

        db.commit()

        student_count = db.scalar(
            select(func.count()).select_from(Student)
        )
        company_count = db.scalar(
            select(func.count()).select_from(Company)
        )
        job_count = db.scalar(
            select(func.count()).select_from(Job)
        )
        application_count = db.scalar(
            select(func.count()).select_from(Application)
        )
        event_count = db.scalar(
            select(func.count()).select_from(Event)
        )

        print("Seed completed successfully.")
        print(f"Students: {student_count}")
        print(f"Companies: {company_count}")
        print(f"Jobs: {job_count}")
        print(f"Applications: {application_count}")
        print(f"Events: {event_count}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_data()