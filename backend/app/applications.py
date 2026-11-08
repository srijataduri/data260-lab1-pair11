from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pymongo import DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from .dependencies import get_current_company, get_current_student
from .events_bus import publish
from .mongo import get_mongo, log_activity, next_id
from .schemas import ApplicationResponse, ApplicationStatusUpdate

router = APIRouter(
    prefix="/applications",
    tags=["applications"],
)

NO_ID = {"_id": 0}

ALLOWED_RESUME_TYPES = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALREADY_APPLIED = "You already applied to this job"


def _company_job_ids(company_id: int) -> list[int]:
    """Mongo has no JOIN: first get this company's job ids, then filter with $in."""
    return [j["id"] for j in get_mongo().jobs.find({"company_id": company_id}, {"id": 1})]


@router.get("/me", response_model=list[ApplicationResponse])
def get_my_applications(current_student: dict = Depends(get_current_student)) -> list[dict]:
    cursor = get_mongo().applications.find(
        {"student_id": current_student["id"]}, NO_ID
    ).sort("applied_at", DESCENDING)
    return list(cursor)


@router.post("/jobs/{job_id}", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
def apply_to_job(
    job_id: int,
    resume: UploadFile = File(...),
    current_student: dict = Depends(get_current_student),
) -> dict:
    db = get_mongo()
    student_id = current_student["id"]

    if not db.jobs.find_one({"id": job_id}, {"_id": 1}):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if db.applications.find_one({"student_id": student_id, "job_id": job_id}, {"_id": 1}):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=ALREADY_APPLIED)
    if resume.content_type not in ALLOWED_RESUME_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Upload a PDF or Word document")

    # The file stays on disk; Mongo stores only its metadata.
    upload_directory = Path("uploads/resumes")
    upload_directory.mkdir(parents=True, exist_ok=True)
    extension = Path(resume.filename or "").suffix.lower() or ".pdf"
    stored_path = upload_directory / f"{uuid4().hex}{extension}"
    contents = resume.file.read()
    stored_path.write_bytes(contents)

    application = {
        "id": next_id("applications"),
        "student_id": student_id,
        "job_id": job_id,
        "resume_path": str(stored_path),          # kept: same API field as Lab 1
        "resume": {                               # Lab 2: resume metadata
            "original_filename": resume.filename,
            "content_type": resume.content_type,
            "size_bytes": len(contents),
        },
        "status": "Pending",
        "applied_at": datetime.now(timezone.utc),
    }
    try:
        db.applications.insert_one(application)
    except DuplicateKeyError:
        # two clicks at once: the (student_id, job_id) unique index stops the second
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=ALREADY_APPLIED)

    application.pop("_id", None)
    log_activity("student", student_id, "applied", job_id=job_id, application_id=application["id"])
    publish("application.created", application["id"],
            {"application_id": application["id"], "student_id": student_id, "job_id": job_id})
    return application


@router.get("/company", response_model=list[ApplicationResponse])
def get_company_applications(current_company: dict = Depends(get_current_company)) -> list[dict]:
    job_ids = _company_job_ids(current_company["id"])
    cursor = get_mongo().applications.find({"job_id": {"$in": job_ids}}, NO_ID).sort(
        "applied_at", DESCENDING
    )
    return list(cursor)


@router.patch("/{application_id}/status", response_model=ApplicationResponse)
def update_application_status(
    application_id: int,
    data: ApplicationStatusUpdate,
    current_company: dict = Depends(get_current_company),
) -> dict:
    # Ownership: only applications to this company's own jobs can be changed
    job_ids = _company_job_ids(current_company["id"])
    application = get_mongo().applications.find_one_and_update(
        {"id": application_id, "job_id": {"$in": job_ids}},
        {"$set": {"status": data.status}},
        projection=NO_ID,
        return_document=ReturnDocument.AFTER,
    )
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found for this company",
        )

    log_activity("company", current_company["id"], "application_status_changed",
                 application_id=application_id, status=data.status)
    publish("application.status_changed", application_id,
            {"application_id": application_id, "student_id": application["student_id"],
             "job_id": application["job_id"], "status": data.status})
    return application


@router.post("/{application_id}/withdraw", response_model=ApplicationResponse)
def withdraw_application(
    application_id: int,
    current_student: dict = Depends(get_current_student),
) -> dict:
    """Lab 2: a student withdraws their own application -> application.updated."""
    db = get_mongo()
    # student_id in the filter = a student can only withdraw their own application
    owner_filter = {"id": application_id, "student_id": current_student["id"]}

    current = db.applications.find_one(owner_filter, {"status": 1})
    if current is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    if current["status"] in {"Accepted", "Rejected", "Withdrawn"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot withdraw an application that is already {current['status']}",
        )

    application = db.applications.find_one_and_update(
        owner_filter,
        {"$set": {"status": "Withdrawn", "withdrawn_at": datetime.now(timezone.utc)}},
        projection=NO_ID,
        return_document=ReturnDocument.AFTER,
    )
    log_activity("student", current_student["id"], "application_withdrawn", application_id=application_id)
    publish("application.updated", application_id,
            {"application_id": application_id, "student_id": current_student["id"],
             "job_id": application["job_id"], "change": "withdrawn", "status": "Withdrawn"})
    return application
