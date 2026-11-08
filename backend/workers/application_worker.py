"""p11-application-worker: application.created / updated / status_changed.

What it writes (both writes are idempotent, so a reprocessed message is harmless):
  notifications -> one notification per event, _id = event_id (upsert)
  job_stats     -> per job, how many applications it has (recounted, not +1)

Run:  python -m backend.workers.application_worker
"""

from datetime import datetime, timezone

from backend.app.mongo import get_mongo
from backend.workers.base import PoisonMessage, run_worker

TOPICS = ["application.created", "application.updated", "application.status_changed"]

MESSAGES = {
    "application.created": "Your application {application_id} for job {job_id} was submitted.",
    "application.updated": "Your application {application_id} for job {job_id} was {change}.",
    "application.status_changed": "Your application {application_id} for job {job_id} is now {status}.",
}


def handle(envelope: dict) -> str:
    db = get_mongo()
    p = envelope["payload"]
    try:
        application_id, student_id, job_id = int(p["application_id"]), int(p["student_id"]), int(p["job_id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise PoisonMessage(f"bad payload: {exc}")

    if db.applications.find_one({"id": application_id}, {"_id": 1}) is None:
        # could be a timing issue (not committed yet), so this one IS retried
        raise LookupError(f"application {application_id} not in database")

    text = MESSAGES[envelope["type"]].format(**{**p, "application_id": application_id, "job_id": job_id})
    db.notifications.update_one(
        {"_id": envelope["event_id"]},                       # same event twice -> same doc
        {"$setOnInsert": {"student_id": student_id, "text": text, "type": envelope["type"],
                          "trace_id": envelope["trace_id"], "created_at": datetime.now(timezone.utc),
                          "read": False}},
        upsert=True,
    )

    count = db.applications.count_documents({"job_id": job_id, "status": {"$ne": "Withdrawn"}})
    db.job_stats.update_one({"job_id": job_id}, {"$set": {"active_applications": count}}, upsert=True)
    return f"notification for student {student_id}; job {job_id} active_applications={count}"


if __name__ == "__main__":
    run_worker("p11-application-worker", TOPICS, handle)
