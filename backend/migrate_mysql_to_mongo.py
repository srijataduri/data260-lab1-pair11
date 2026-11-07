"""One-off migration: copy the Lab 1 MySQL data into MongoDB (Lab 2, Part 3).

Run from the repo root:
    python -m backend.migrate_mysql_to_mongo

Safe to re-run: every row is upserted by its integer id, so running it twice
gives the same result instead of duplicates.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select

from .app.database import SessionLocal
from .app.models import (
    Application,
    Company,
    Event,
    EventRegistration,
    Job,
    Student,
    StudentPreference,
)
from .app.models_assistant import SavedEvent, SavedJob
from .app.mongo import ensure_indexes, get_mongo

# MySQL table (model) -> Mongo collection
TABLES = [
    (Student, "students"),
    (Company, "companies"),
    (Job, "jobs"),
    (Application, "applications"),
    (Event, "events"),
    (EventRegistration, "event_registrations"),
    (StudentPreference, "student_preferences"),
]


def to_bson(value):
    """BSON has no Decimal or date-only type."""
    if isinstance(value, Decimal):
        return float(value)                 # salary, cgpa
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat()            # "2026-11-07": still sorts and compares correctly
    return value


def row_to_doc(row) -> dict:
    return {c.name: to_bson(getattr(row, c.name)) for c in row.__table__.columns}


def upsert_all(coll, docs: list[dict]) -> None:
    for doc in docs:
        coll.replace_one({"id": doc["id"]}, doc, upsert=True)


def set_counter(db, name: str) -> None:
    """Make next_id() continue after the highest migrated id."""
    top = db[name].find_one(sort=[("id", -1)], projection={"id": 1})
    if top:
        db.counters.update_one({"_id": name}, {"$max": {"seq": top["id"]}}, upsert=True)


def main() -> None:
    db = get_mongo()
    ensure_indexes()
    report = []

    with SessionLocal() as sql:
        for model, name in TABLES:
            rows = sql.scalars(select(model)).all()
            upsert_all(db[name], [row_to_doc(r) for r in rows])
            set_counter(db, name)
            report.append((model.__tablename__, len(rows), name, db[name].count_documents({})))

        # saved_jobs + saved_events -> one saved_items collection.
        # New ids are assigned here because the two MySQL tables both start at 1.
        saved = []
        for r in sql.scalars(select(SavedJob).order_by(SavedJob.id)).all():
            saved.append({"student_id": r.student_id, "item_type": "job",
                          "item_id": r.job_id, "saved_at": r.saved_at})
        for r in sql.scalars(select(SavedEvent).order_by(SavedEvent.id)).all():
            saved.append({"student_id": r.student_id, "item_type": "event",
                          "item_id": r.event_id, "saved_at": r.saved_at})
        for i, doc in enumerate(saved, start=1):
            doc["id"] = i
        upsert_all(db.saved_items, saved)
        set_counter(db, "saved_items")
        report.append(("saved_jobs+saved_events", len(saved), "saved_items",
                       db.saved_items.count_documents({})))

    print("Xu Wang | DATA 260 Lab 2 | MySQL -> MongoDB migration")
    print(f"{'MySQL table':<26}{'rows':>6}   {'Mongo collection':<22}{'docs':>6}")
    for table, n_rows, coll, n_docs in report:
        flag = "" if n_rows == n_docs else "   <-- MISMATCH"
        print(f"{table:<26}{n_rows:>6}   {coll:<22}{n_docs:>6}{flag}")


if __name__ == "__main__":
    main()
