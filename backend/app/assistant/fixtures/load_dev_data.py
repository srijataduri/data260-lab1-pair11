"""Small, re-runnable dev dataset so Part B can be built before Srija's
official seed generator (300 jobs / 1,500 applications / 200 students /
50 companies / 100 events, random_state=11) exists.

Covers exactly what the five required test queries need:
  * 3 students in the three CITY_SET cities, one of them with NO preferences
  * remote data-science internships, and salary/city spread so the
    "closer or higher paying" follow-up has something to refine
  * events in Oct-Dec 2026 with Computer Science in eligibility_majors
  * no company named "Vertex Dynamics" and no "volunteer" category, which
    is the absent-data case for test 5

Idempotent: every row it creates belongs to a @dev.local account, and those
are deleted and rebuilt on each run. It never touches Srija's data.

    python -m backend.app.assistant.fixtures.load_dev_data
"""

from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta

from sqlalchemy import select

from ... import models
from ...database import SessionLocal
from ...models_assistant import (
    Event,
    EventRegistration,
    SavedEvent,
    SavedJob,
    StudentPreference,
)

SEED = 11
DEV_DOMAIN = "@dev.local"
CITIES = ["Santa Clara", "Sunnyvale", "Cupertino"]
CATEGORIES = ["full time", "part time", "on campus", "internship"]
SKILL_POOL = [
    "Python", "SQL", "Pandas", "Machine Learning", "React",
    "FastAPI", "Spark", "Tableau", "Java", "Docker",
]
TITLES = [
    "Data Science Intern", "Data Analyst Intern", "Machine Learning Intern",
    "Software Engineer Intern", "Backend Engineer", "Data Engineer",
    "Business Analyst", "Research Assistant",
]


def wipe_dev_rows(db) -> None:
    students = db.scalars(
        select(models.Student).where(models.Student.email.like(f"%{DEV_DOMAIN}"))
    ).all()
    companies = db.scalars(
        select(models.Company).where(models.Company.email.like(f"%{DEV_DOMAIN}"))
    ).all()
    student_ids = [s.id for s in students]
    company_ids = [c.id for c in companies]

    jobs = (
        db.scalars(select(models.Job).where(models.Job.company_id.in_(company_ids))).all()
        if company_ids else []
    )
    events = (
        db.scalars(select(Event).where(Event.company_id.in_(company_ids))).all()
        if company_ids else []
    )
    job_ids = [j.id for j in jobs]
    event_ids = [e.id for e in events]

    for model, column, values in (
        (SavedJob, SavedJob.job_id, job_ids),
        (SavedEvent, SavedEvent.event_id, event_ids),
        (EventRegistration, EventRegistration.event_id, event_ids),
        (models.Application, models.Application.job_id, job_ids),
        (StudentPreference, StudentPreference.student_id, student_ids),
    ):
        if values:
            for row in db.scalars(select(model).where(column.in_(values))).all():
                db.delete(row)
    db.flush()

    for row in jobs + events + students + companies:
        db.delete(row)
    db.commit()


def load(db) -> None:
    rng = random.Random(SEED)
    today = date.today()

    companies = [
        models.Company(
            name=name,
            email=f"{slug}{DEV_DOMAIN}",
            password_hash="dev-placeholder-not-a-real-hash",
            location=city,
            description=f"{name} builds data products in {city}.",
            contact_information=f"careers{DEV_DOMAIN}",
        )
        for name, slug, city in [
            ("Northline Analytics", "northline", "Santa Clara"),
            ("Baywell Systems", "baywell", "Sunnyvale"),
        ]
    ]
    db.add_all(companies)
    db.flush()

    students = [
        models.Student(
            name=name,
            email=f"{slug}{DEV_DOMAIN}",
            password_hash="dev-placeholder-not-a-real-hash",
            college_name="San Jose State University",
            city=city,
            state="CA",
            major=major,
            degree="M.S.",
            graduation_year=2027,
            skillset="Python, SQL, Pandas",
        )
        for name, slug, city, major in [
            ("Dev Student One", "student1", "Sunnyvale", "Data Science"),
            ("Dev Student Two", "student2", "Santa Clara", "Computer Science"),
            ("Dev Student Three", "student3", "Cupertino", "Computer Science"),
        ]
    ]
    db.add_all(students)
    db.flush()

    # Student 3 deliberately has NO preferences row.
    db.add_all([
        StudentPreference(
            student_id=students[0].id,
            preferred_categories="internship",
            preferred_cities="Sunnyvale",
            preferred_skills="Python, Machine Learning",
            event_interests="career fair, info session",
        ),
        StudentPreference(
            student_id=students[1].id,
            preferred_categories="full time,internship",
            preferred_cities="Santa Clara,Cupertino",
            preferred_skills="React, FastAPI",
            event_interests="workshop",
        ),
    ])

    jobs: list[models.Job] = []
    for index in range(30):
        title = TITLES[index % len(TITLES)]
        category = "internship" if "Intern" in title else rng.choice(CATEGORIES)
        remote = index % 5 == 0
        skills = ", ".join(rng.sample(SKILL_POOL, 3))
        if "Data Science" in title or "Machine Learning" in title:
            skills = "Python, Machine Learning, " + rng.choice(["Pandas", "Spark"])
        jobs.append(
            models.Job(
                company_id=companies[index % 2].id,
                title=title,
                posting_date=today - timedelta(days=rng.randint(1, 30)),
                deadline=today + timedelta(days=rng.randint(10, 90)),
                location="Remote" if remote else CITIES[index % 3],
                salary=rng.choice([3200, 4000, 4800, 5600, 7200, 9000]),
                description=f"{title} working on data products. Apply early.",
                category=category,
                skills=skills,
                is_remote=remote,
            )
        )
    db.add_all(jobs)

    first_of_next_month = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
    events: list[Event] = []
    for index in range(10):
        events.append(
            Event(
                company_id=companies[index % 2].id,
                name=[
                    "Fall Career Fair", "Data Science Info Session",
                    "Resume Workshop", "Tech Talk: LLMs in Production",
                    "Mock Interview Night",
                ][index % 5]
                + f" #{index + 1}",
                description="Open session for students. Bring a resume.",
                event_date=first_of_next_month + timedelta(days=index * 7),
                event_time=time(17, 30),
                location=CITIES[index % 3],
                eligibility="Open to Computer Science and Data Science students, all years."
                if index % 2 == 0
                else "Open to Business students only.",
                eligibility_majors="Computer Science,Data Science"
                if index % 2 == 0
                else "Business Administration",
            )
        )
    db.add_all(events)
    db.commit()

    print(
        f"dev data loaded at {datetime.now():%Y-%m-%d %H:%M}: "
        f"{len(companies)} companies, {len(students)} students "
        f"(student3 has no preferences), {len(jobs)} jobs, {len(events)} events"
    )


if __name__ == "__main__":
    session = SessionLocal()
    try:
        wipe_dev_rows(session)
        load(session)
    finally:
        session.close()
