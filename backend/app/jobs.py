from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo import DESCENDING, ReturnDocument

from .dependencies import get_current_company
from .events_bus import publish
from .mongo import contains, get_mongo, log_activity, next_id, to_bson
from .schemas import JobCreate, JobResponse, JobUpdate

router = APIRouter(
    prefix="/jobs",
    tags=["jobs"],
)

NO_ID = {"_id": 0}


def _job_not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(data: JobCreate, current_company: dict = Depends(get_current_company)) -> dict:
    job = to_bson(data.model_dump())
    job["posting_date"] = job["posting_date"] or date.today().isoformat()
    job["id"] = next_id("jobs")
    job["company_id"] = current_company["id"]
    job["created_at"] = datetime.now(timezone.utc)

    get_mongo().jobs.insert_one(job)
    job.pop("_id", None)
    log_activity("company", current_company["id"], "job_created", job_id=job["id"])
    publish("job.created", job["id"], {"job_id": job["id"], "company_id": job["company_id"], "title": job["title"]})
    return job


@router.get("/company", response_model=list[JobResponse])
def get_company_jobs(current_company: dict = Depends(get_current_company)) -> list[dict]:
    cursor = get_mongo().jobs.find({"company_id": current_company["id"]}, NO_ID).sort(
        [("created_at", DESCENDING), ("id", DESCENDING)]
    )
    return list(cursor)


@router.put("/{job_id}", response_model=JobResponse)
def update_company_job(
    job_id: int,
    data: JobUpdate,
    current_company: dict = Depends(get_current_company),
) -> dict:
    updates = to_bson(data.model_dump(exclude_unset=True))
    # company_id in the filter = ownership check: another company's job -> 404
    owner_filter = {"id": job_id, "company_id": current_company["id"]}

    if not updates:
        job = get_mongo().jobs.find_one(owner_filter, NO_ID)
    else:
        job = get_mongo().jobs.find_one_and_update(
            owner_filter, {"$set": updates}, projection=NO_ID,
            return_document=ReturnDocument.AFTER,
        )
    if not job:
        raise _job_not_found()
    return job


@router.delete("/{job_id}")
def delete_company_job(job_id: int, current_company: dict = Depends(get_current_company)) -> dict:
    db = get_mongo()
    owner_filter = {"id": job_id, "company_id": current_company["id"]}

    if not db.jobs.find_one(owner_filter, {"_id": 1}):
        raise _job_not_found()
    if db.applications.find_one({"job_id": job_id}, {"_id": 1}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a job with existing applications",
        )

    db.jobs.delete_one(owner_filter)
    log_activity("company", current_company["id"], "job_deleted", job_id=job_id)
    return {"message": "Job deleted successfully", "job_id": job_id}


@router.get("", response_model=list[JobResponse])
def search_jobs(
    q: str | None = Query(default=None, description="Search title, description, or skills"),
    location: str | None = None,
    category: str | None = None,
    min_salary: Optional[Decimal] = Query(default=None, ge=0),
    max_salary: Optional[Decimal] = Query(default=None, ge=0),
    is_remote: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> list[dict]:
    query: dict = {}

    if q:
        query["$or"] = [{"title": contains(q)}, {"description": contains(q)}, {"skills": contains(q)}]
    if location:
        query["location"] = contains(location)
    if category:
        query["category"] = contains(category)

    salary: dict = {}
    if min_salary is not None:
        salary["$gte"] = float(min_salary)
    if max_salary is not None:
        salary["$lte"] = float(max_salary)
    if salary:
        query["salary"] = salary

    if is_remote is not None:
        query["is_remote"] = is_remote

    cursor = (
        get_mongo().jobs.find(query, NO_ID)
        .sort([("posting_date", DESCENDING), ("id", DESCENDING)])
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return list(cursor)


@router.get("/{job_id}", response_model=JobResponse)
def get_job_details(job_id: int) -> dict:
    job = get_mongo().jobs.find_one({"id": job_id}, NO_ID)
    if not job:
        raise _job_not_found()
    return job
