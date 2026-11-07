"""Seed one student's learned memory with 62 entries (Lab 2, Part 3).

Run from the repo root (resets that student's memory each time):
    python -m backend.seed_memory            # student 1
    python -m backend.seed_memory 7          # another student

Designed so consolidation has real work to do:
  3 exact duplicates      (same text, different dates)
  3 contradictions        (older fact replaced by a newer one)
 21 near-duplicates       (same meaning, different wording)
 32 unique facts (+ the 3 newer sides of the contradictions)
If consolidation is perfect: 62 - 3 - 3 - 21 = 35 entries (< 40).

The answer key (which entry is what) is written to reports/lab2/memory/seed_key.json
for checking the result. It is NOT stored in MongoDB, so the model never sees it.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .app.assistant.memory import format_line
from .app.mongo import ensure_indexes, get_mongo

# (key, date, category, description, kind, refers_to)
#   kind: unique | exact_dup | near_dup | contra_old | contra_new
#   refers_to: the key of the entry this one duplicates / contradicts
SEED = [
    # ---------------- preference
    ("P1", "2026-09-02", "preference", "Prefers internships over full-time roles.", "unique", None),
    ("P2", "2026-09-05", "preference", "Prefers jobs in Sunnyvale.", "unique", None),
    ("P3", "2026-09-12", "preference", "Prefers jobs located in Sunnyvale.", "near_dup", "P2"),
    ("P4", "2026-09-20", "preference", "Likes Sunnyvale as a work location.", "near_dup", "P2"),
    ("P5", "2026-09-03", "preference", "Prefers remote jobs only.", "contra_old", "P6"),
    ("P6", "2026-10-20", "preference", "Now wants on-site jobs; no longer interested in remote work.", "contra_new", "P5"),
    ("P7", "2026-09-08", "preference", "Prefers mid-size companies (100-1000 employees).", "unique", None),
    ("P8", "2026-09-18", "preference", "Interested in data science roles.", "unique", None),
    ("P9", "2026-09-25", "preference", "Interested in data science positions.", "near_dup", "P8"),
    ("P10", "2026-10-02", "preference", "Interested in data science roles.", "exact_dup", "P8"),
    ("P11", "2026-09-10", "preference", "Not interested in finance companies.", "contra_old", "P12"),
    ("P12", "2026-10-25", "preference", "Now open to fintech companies.", "contra_new", "P11"),
    ("P13", "2026-09-14", "preference", "Prefers events in the evening.", "unique", None),
    ("P14", "2026-10-05", "preference", "Prefers evening events after 5 pm.", "near_dup", "P13"),
    # ---------------- goal
    ("G1", "2026-09-01", "goal", "Wants a summer 2027 internship.", "unique", None),
    ("G2", "2026-09-09", "goal", "Looking for a summer 2027 internship.", "near_dup", "G1"),
    ("G3", "2026-09-21", "goal", "Goal: land a summer internship in 2027.", "near_dup", "G1"),
    ("G4", "2026-09-04", "goal", "Wants to become a machine learning engineer.", "unique", None),
    ("G5", "2026-09-30", "goal", "Long-term goal is to work as a machine learning engineer.", "near_dup", "G4"),
    ("G6", "2026-09-06", "goal", "Wants to attend at least two career fairs this semester.", "unique", None),
    ("G7", "2026-10-08", "goal", "Plans to attend two or more career fairs this semester.", "near_dup", "G6"),
    ("G8", "2026-09-11", "goal", "Expects to graduate in May 2027.", "contra_old", "G9"),
    ("G9", "2026-10-28", "goal", "Graduation moved to December 2027.", "contra_new", "G8"),
    ("G10", "2026-09-16", "goal", "Wants to improve resume before applying.", "unique", None),
    ("G11", "2026-10-12", "goal", "Wants to improve resume before applying.", "exact_dup", "G10"),
    ("G12", "2026-09-27", "goal", "Wants to network with alumni at Apple.", "unique", None),
    # ---------------- skill
    ("S1", "2026-09-02", "skill", "Knows Python well.", "unique", None),
    ("S2", "2026-09-15", "skill", "Strong in Python.", "near_dup", "S1"),
    ("S3", "2026-10-01", "skill", "Python is the strongest programming skill.", "near_dup", "S1"),
    ("S4", "2026-09-07", "skill", "Knows SQL.", "unique", None),
    ("S5", "2026-09-22", "skill", "Comfortable writing SQL queries.", "near_dup", "S4"),
    ("S6", "2026-09-13", "skill", "Learning Kafka in DATA 260.", "unique", None),
    ("S7", "2026-10-15", "skill", "Has hands-on Kafka experience from DATA 260 Lab 2.", "near_dup", "S6"),
    ("S8", "2026-09-17", "skill", "Has used Docker.", "unique", None),
    ("S9", "2026-10-03", "skill", "Has used Docker.", "exact_dup", "S8"),
    ("S10", "2026-09-19", "skill", "Knows React basics.", "unique", None),
    ("S11", "2026-09-24", "skill", "Familiar with pandas and scikit-learn.", "unique", None),
    ("S12", "2026-10-10", "skill", "Uses pandas and scikit-learn for data analysis.", "near_dup", "S11"),
    ("S13", "2026-09-29", "skill", "Has no Java experience.", "unique", None),
    # ---------------- constraint
    ("C1", "2026-09-03", "constraint", "Needs a minimum salary of $5,000 per month.", "unique", None),
    ("C2", "2026-09-26", "constraint", "Minimum acceptable salary is $5,000/month.", "near_dup", "C1"),
    ("C3", "2026-09-05", "constraint", "Cannot relocate outside the Bay Area.", "unique", None),
    ("C4", "2026-09-23", "constraint", "Must stay in the Bay Area; will not relocate.", "near_dup", "C3"),
    ("C5", "2026-09-08", "constraint", "Only available for part-time work during the semester.", "unique", None),
    ("C6", "2026-10-06", "constraint", "Can only work part-time while classes are in session.", "near_dup", "C5"),
    ("C7", "2026-09-12", "constraint", "Does not have a car; needs jobs near Caltrain.", "unique", None),
    ("C8", "2026-09-28", "constraint", "No car, so prefers jobs reachable by Caltrain.", "near_dup", "C7"),
    ("C9", "2026-09-15", "constraint", "Busy on Tuesday evenings (class).", "unique", None),
    ("C10", "2026-10-09", "constraint", "Has class on Tuesday evenings and cannot attend events then.", "near_dup", "C9"),
    ("C11", "2026-10-14", "constraint", "Available to start internships from June 2027.", "unique", None),
    # ---------------- history
    ("H1", "2026-09-04", "history", "Applied to a data analyst internship at Company 3.", "unique", None),
    ("H2", "2026-09-18", "history", "Searched for data science internships in Sunnyvale.", "unique", None),
    ("H3", "2026-09-20", "history", "Searched again for Sunnyvale data science internships.", "near_dup", "H2"),
    ("H4", "2026-09-24", "history", "Saved an ML engineer internship posting.", "unique", None),
    ("H5", "2026-10-04", "history", "Registered for the Fall career fair.", "unique", None),
    ("H6", "2026-10-07", "history", "Signed up for the Fall career fair.", "near_dup", "H5"),
    ("H7", "2026-10-11", "history", "Asked about resume workshops.", "unique", None),
    ("H8", "2026-10-13", "history", "Asked whether there are resume workshops this month.", "near_dup", "H7"),
    ("H9", "2026-10-18", "history", "Withdrew an application to a backend role.", "unique", None),
    ("H10", "2026-10-22", "history", "Saved two data science events.", "unique", None),
    ("H11", "2026-10-26", "history", "Asked for internships at fintech companies.", "unique", None),
    ("H12", "2026-10-30", "history", "Searched for on-site internships in Sunnyvale.", "unique", None),
]

OUT_DIR = Path("reports/lab2/memory")


def main(student_id: int) -> None:
    ensure_indexes()
    db = get_mongo()
    db.student_memory.delete_many({"student_id": student_id})       # repeatable

    now = datetime.now(timezone.utc)
    docs = [
        {"id": i, "student_id": student_id, "date": d, "category": c, "description": text,
         "created_at": now}
        for i, (_key, d, c, text, _kind, _ref) in enumerate(SEED, start=1)
    ]
    db.student_memory.insert_many(docs)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    key = [{"id": i, "key": k, "kind": kind, "refers_to": ref, "line": f"{d} | {c} | {t}"}
           for i, (k, d, c, t, kind, ref) in enumerate(SEED, start=1)]
    (OUT_DIR / "seed_key.json").write_text(json.dumps(key, indent=2))

    stored = list(db.student_memory.find({"student_id": student_id}).sort([("date", 1), ("id", 1)]))
    lines = [f"Xu Wang | DATA 260 Lab 2 | memory BEFORE consolidation (student {student_id})",
             f"entries: {len(stored)}"]
    lines += [f"{e['id']:>3}. {format_line(e)}" for e in stored]
    (OUT_DIR / "memory_before.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:2]))
    kinds = {}
    for _k, _d, _c, _t, kind, _r in SEED:
        kinds[kind] = kinds.get(kind, 0) + 1
    print("designed:", kinds)
    print(f"saved {OUT_DIR / 'memory_before.txt'} and {OUT_DIR / 'seed_key.json'}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
