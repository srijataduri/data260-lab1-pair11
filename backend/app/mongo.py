"""MongoDB connection and collection setup (Lab 2, Part 3).

Every other module gets the database through get_mongo(), so the
connection string lives in exactly one place (MONGO_URI / MONGO_DB).
"""

from pymongo import ASCENDING, MongoClient, ReturnDocument
from pymongo.database import Database

from .config import settings

_client: MongoClient | None = None


def get_mongo() -> Database:
    """Return the p11_handshake database, creating the client once."""
    global _client
    if _client is None:
        from .tracing import DB_LISTENER        # times every DB command for the current trace

        _client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=5000,
                              event_listeners=[DB_LISTENER])
    return _client[settings.mongo_db]


def next_id(name: str) -> int:
    """Integer auto-increment, so API ids stay the same as in Lab 1.

    counters holds one document per collection: {_id: "jobs", seq: 42}.
    $inc is atomic, so two requests never get the same id.
    """
    doc = get_mongo().counters.find_one_and_update(
        {"_id": name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return doc["seq"]


# Collections that carry an integer "id" field (unique per collection).
ID_COLLECTIONS = [
    "students",
    "companies",
    "jobs",
    "applications",
    "events",
    "event_registrations",
    "student_preferences",
    "saved_items",
]


def ensure_indexes() -> None:
    """Create indexes once at startup. create_index is a no-op if it exists."""
    db = get_mongo()

    for name in ID_COLLECTIONS:
        db[name].create_index("id", unique=True)

    # Accounts: one account per email
    db.students.create_index("email", unique=True)
    db.companies.create_index("email", unique=True)

    # Search filters used by the job / event / student-search routes
    db.students.create_index("city")
    db.students.create_index("major")
    db.jobs.create_index("company_id")
    db.jobs.create_index("location")
    db.jobs.create_index("category")
    db.jobs.create_index("deadline")
    db.events.create_index("company_id")
    db.events.create_index("event_date")

    # Same rules as the old MySQL UniqueConstraints
    db.applications.create_index(
        [("student_id", ASCENDING), ("job_id", ASCENDING)], unique=True
    )
    db.event_registrations.create_index(
        [("student_id", ASCENDING), ("event_id", ASCENDING)], unique=True
    )
    db.student_preferences.create_index("student_id", unique=True)
    # saved_jobs + saved_events from Lab 1 merged into one collection
    db.saved_items.create_index(
        [("student_id", ASCENDING), ("item_type", ASCENDING), ("item_id", ASCENDING)],
        unique=True,
    )

    # Sessions: TTL index -> Mongo deletes a session once expires_at passes
    db.sessions.create_index("session_id", unique=True)
    db.sessions.create_index("expires_at", expireAfterSeconds=0)

    # Part 3 memory: rules, learned memory, conversations
    db.assistant_rules.create_index("id", unique=True)
    db.student_memory.create_index([("student_id", ASCENDING), ("date", ASCENDING)])
    db.conversations.create_index("conversation_id", unique=True)
    db.conversations.create_index("student_id")
    db.conversations.create_index("expires_at", expireAfterSeconds=0)   # idle conversations expire
    db.traces.create_index("trace_id", unique=True)

    # Activity log: newest first per user
    db.activity_logs.create_index([("actor_id", ASCENDING), ("ts", ASCENDING)])


def ping() -> bool:
    get_mongo().command("ping")
    return True


def log_activity(actor_type: str, actor_id: int, action: str, **details) -> None:
    """Append one line to activity_logs (login, logout, apply, register, ...)."""
    from datetime import datetime, timezone

    get_mongo().activity_logs.insert_one(
        {
            "actor_type": actor_type,
            "actor_id": actor_id,
            "action": action,
            "details": details,
            "ts": datetime.now(timezone.utc),
        }
    )


def to_bson(values: dict) -> dict:
    """Make request data storable: Decimal -> float, date -> "YYYY-MM-DD".

    Same rules as the migration script, so migrated docs and new docs
    look exactly the same.
    """
    from datetime import date, datetime
    from decimal import Decimal

    out = {}
    for key, value in values.items():
        if isinstance(value, Decimal):
            value = float(value)
        elif isinstance(value, date) and not isinstance(value, datetime):
            value = value.isoformat()
        out[key] = value
    return out


def contains(text: str) -> dict:
    """Case-insensitive "contains" filter, the Mongo version of SQL ILIKE '%text%'.

    re.escape stops user input like ".*" from being treated as a regex.
    """
    import re

    return {"$regex": re.escape(text), "$options": "i"}
