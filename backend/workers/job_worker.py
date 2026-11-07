"""p11-job-worker: job.created -> search index.

Builds job_search_index: one document per job with the company name copied in
and one lowercase "text" field, so a search needs no second lookup for the
company. Upsert by job_id = idempotent.

Run:  python -m backend.workers.job_worker
"""

from datetime import datetime, timezone

from backend.app.mongo import get_mongo
from backend.workers.base import PoisonMessage, run_worker


def handle(envelope: dict) -> str:
    db = get_mongo()
    try:
        job_id = int(envelope["payload"]["job_id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise PoisonMessage(f"bad payload: {exc}")

    job = db.jobs.find_one({"id": job_id}, {"_id": 0})
    if job is None:
        raise LookupError(f"job {job_id} not in database")
    company = db.companies.find_one({"id": job["company_id"]}, {"name": 1}) or {}

    words = [job["title"], company.get("name", ""), job["location"], job["category"], job.get("skills") or ""]
    db.job_search_index.update_one(
        {"job_id": job_id},
        {"$set": {"job_id": job_id, "title": job["title"], "company": company.get("name"),
                  "location": job["location"], "category": job["category"], "deadline": job["deadline"],
                  "text": " ".join(words).lower(), "indexed_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    return f"indexed job {job_id} ({job['title']} @ {company.get('name')})"


if __name__ == "__main__":
    run_worker("p11-job-worker", ["job.created"], handle)
