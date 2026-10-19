"""Count (and optionally clear) a student's saved jobs, straight from the database.

The confirmation gate's whole claim is that nothing is written until the
student approves. The assistant saying "nothing was saved" is exactly the
claim under test, so the check has to read the table rather than the answer.

    python scripts/saved_rows.py              # count for student 1
    python scripts/saved_rows.py --reset      # clear first, then count
    python scripts/saved_rows.py --student 2  # another student
"""
import argparse
import sys

sys.path.insert(0, "backend")

from sqlalchemy import delete, func, select   # noqa: E402

from app.database import SessionLocal          # noqa: E402
from app.models_assistant import SavedEvent, SavedJob   # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--student", type=int, default=1)
    parser.add_argument("--reset", action="store_true",
                        help="delete this student's saved rows first")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        if args.reset:
            for model in (SavedJob, SavedEvent):
                db.execute(delete(model).where(model.student_id == args.student))
            db.commit()
            print(f"cleared saved rows for student {args.student}")

        for label, model in (("saved_jobs", SavedJob), ("saved_events", SavedEvent)):
            count = db.scalar(
                select(func.count()).select_from(model)
                .where(model.student_id == args.student)
            ) or 0
            print(f"{label} rows for student {args.student}: {count}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
