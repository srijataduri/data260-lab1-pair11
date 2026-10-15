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

CITIES = [
    "Santa Clara",
    "Sunnyvale",
    "Cupertino",
]

EMPLOYMENT_TYPES = [
    "Full Time",
    "Part Time",
    "On Campus",
    "Internship",
]

JOB_ROLES = [
    "Data Science Analyst",
    "Software Engineering Intern",
    "Business Intelligence Analyst",
    "Marketing Data Analyst",
    "Machine Learning Assistant",
    "Data Visualization Analyst",
    "Database Analyst",
    "Product Analytics Associate",
]

SKILLS = [
    "Python, SQL",
    "Python, Machine Learning",
    "JavaScript, React",
    "SQL, Tableau",
]

MAJORS = [
    "Computer Science",
    "Data Science",
    "Data Analytics",
    "Information Systems",
    "Business Analytics",
    "Software Engineering",
]

EVENT_ELIGIBILITY = [
    "Open to Computer Science and Data Science students",
    "Open to Data Analytics and Business Analytics students",
    "Open to Software Engineering and Information Systems students",
    "Open to all students interested in technology careers",
    "Open to Computer Science students",
    "Open to Data Science students",
]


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
                    major=rng.choice(MAJORS),
                    graduation_year=rng.choice([2026, 2027, 2028]),
                    cgpa=Decimal(str(rng.choice([3.20, 3.50, 3.70, 3.90]))),
                    skillset=rng.choice(SKILLS),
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

        today = date.today()

        jobs = list(db.scalars(select(Job)).all())

        for number in range(len(jobs) + 1, TARGET_JOBS + 1):
            company = companies[(number - 1) % len(companies)]
            employment_type = EMPLOYMENT_TYPES[
                (number - 1) % len(EMPLOYMENT_TYPES)
            ]
            job_role = JOB_ROLES[(number - 1) % len(JOB_ROLES)]

            jobs.append(
                Job(
                    company_id=company.id,
                    title=f"{job_role} - {employment_type} {number}",
                    posting_date=today - timedelta(days=rng.randint(1, 120)),
                    deadline=today + timedelta(days=rng.randint(7, 90)),
                    location=rng.choice(CITIES),
                    salary=Decimal(
                        str(rng.choice([65000, 75000, 85000, 95000]))
                    ),
                    description=(
                        f"Work as a {job_role.lower()} and contribute "
                        "to useful business insights."
                    ),
                    category=employment_type,
                    skills=rng.choice(SKILLS),
                    is_remote=rng.choice([True, False]),
                )
            )

        db.add_all(jobs)
        db.flush()

        # Update all existing jobs as well, not only newly-created jobs.
        for index, job in enumerate(jobs, start=1):
            employment_type = EMPLOYMENT_TYPES[
                (index - 1) % len(EMPLOYMENT_TYPES)
            ]
            job_role = JOB_ROLES[(index - 1) % len(JOB_ROLES)]

            job.title = f"{job_role} - {employment_type} {index}"
            job.category = employment_type
            job.description = (
                f"Work as a {job_role.lower()} and contribute "
                "to useful business insights."
            )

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
                    status=rng.choice(
                        [
                            "Pending",
                            "Reviewed",
                            "Accepted",
                            "Rejected",
                        ]
                    ),
                )
            )

        events = list(db.scalars(select(Event)).all())

        for number in range(len(events) + 1, TARGET_EVENTS + 1):
            company = companies[(number - 1) % len(companies)]

            events.append(
                Event(
                    company_id=company.id,
                    name=f"Career Event {number}",
                    description=(
                        "Career and networking event for students."
                    ),
                    event_date=today + timedelta(days=rng.randint(1, 120)),
                    event_time=rng.choice(
                        ["10:00 AM", "1:00 PM", "3:00 PM"]
                    ),
                    location=rng.choice(CITIES),
                    eligibility=EVENT_ELIGIBILITY[
                        (number - 1) % len(EVENT_ELIGIBILITY)
                    ],
                )
            )

        db.add_all(events)
        db.flush()

        # Update eligibility for existing events too.
        for index, event in enumerate(events, start=1):
            event.eligibility = EVENT_ELIGIBILITY[
                (index - 1) % len(EVENT_ELIGIBILITY)
            ]

        # Keep approximately one-third of students without preferences.
        existing_preferences = {
            preference.student_id: preference
            for preference in db.scalars(
                select(StudentPreference)
            ).all()
        }

        for student in students:
            # Every third student has no saved preferences.
            if student.id % 3 == 0:
                preference = existing_preferences.get(student.id)

                if preference is not None:
                    db.delete(preference)

                continue

            first_city = CITIES[(student.id - 1) % len(CITIES)]
            preferred_cities = [first_city]

            # Some students receive a second preferred city.
            if student.id % 2 == 0:
                second_city = CITIES[student.id % len(CITIES)]

                if second_city != first_city:
                    preferred_cities.append(second_city)

            preferred_cities_text = ", ".join(preferred_cities)

            preference = existing_preferences.get(student.id)

            if preference is None:
                db.add(
                    StudentPreference(
                        student_id=student.id,
                        preferred_cities=preferred_cities_text,
                        preferred_categories=", ".join(
                            EMPLOYMENT_TYPES[:2]
                        ),
                        preferred_skills="Python, SQL",
                        minimum_salary=Decimal("65000"),
                    )
                )
            else:
                preference.preferred_cities = preferred_cities_text
                preference.preferred_categories = ", ".join(
                    EMPLOYMENT_TYPES[:2]
                )
                preference.preferred_skills = "Python, SQL"
                preference.minimum_salary = Decimal("65000")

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
        preference_count = db.scalar(
            select(func.count()).select_from(StudentPreference)
        )

        print("Seed completed successfully.")
        print(f"Students: {student_count}")
        print(f"Companies: {company_count}")
        print(f"Jobs: {job_count}")
        print(f"Applications: {application_count}")
        print(f"Events: {event_count}")
        print(f"Students with preferences: {preference_count}")
        print(
            f"Students without preferences: "
            f"{student_count - preference_count}"
        )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_data()