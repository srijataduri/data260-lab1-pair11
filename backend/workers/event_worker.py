"""p11-event-worker: event.registration_created.

Writes (idempotent):
  notifications -> confirmation for the student, _id = event_id (upsert)
  event_stats   -> per event, number of registrations (recounted, not +1)

Run:  python -m backend.workers.event_worker
"""

from datetime import datetime, timezone

from backend.app.mongo import get_mongo
from backend.workers.base import PoisonMessage, run_worker


def handle(envelope: dict) -> str:
    db = get_mongo()
    p = envelope["payload"]
    try:
        event_id, student_id = int(p["event_id"]), int(p["student_id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise PoisonMessage(f"bad payload: {exc}")

    event = db.events.find_one({"id": event_id}, {"name": 1, "event_date": 1})
    if event is None:
        raise LookupError(f"event {event_id} not in database")

    db.notifications.update_one(
        {"_id": envelope["event_id"]},
        {"$setOnInsert": {"student_id": student_id, "type": envelope["type"],
                          "text": f"You are registered for {event['name']} on {event['event_date']}.",
                          "trace_id": envelope["trace_id"], "created_at": datetime.now(timezone.utc),
                          "read": False}},
        upsert=True,
    )
    count = db.event_registrations.count_documents({"event_id": event_id})
    db.event_stats.update_one({"event_id": event_id}, {"$set": {"registrations": count}}, upsert=True)
    return f"notification for student {student_id}; event {event_id} registrations={count}"


if __name__ == "__main__":
    run_worker("p11-event-worker", ["event.registration_created"], handle)
