from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .dependencies import get_current_company, get_current_student
from .models import Application, Company, Job, Student
from .schemas import ApplicationResponse, ApplicationStatusUpdate


router = APIRouter(
    prefix="/applications",
    tags=["applications"],
)


@router.get(
    "/me",
    response_model=list[ApplicationResponse],
)
def get_my_applications(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[Application]:
    applications = db.scalars(
        select(Application)
        .where(Application.student_id == current_student.id)
        .order_by(Application.applied_at.desc())
    ).all()

    return list(applications)


@router.post(
    "/jobs/{job_id}",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def apply_to_job(
    job_id: int,
    resume: UploadFile = File(...),
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> Application:
    job = db.get(Job, job_id)

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    existing_application = db.scalar(
        select(Application).where(
            Application.student_id == current_student.id,
            Application.job_id == job_id,
        )
    )

    if existing_application:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already applied to this job",
        )

    allowed_types = {
        "application/pdf",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }

    if resume.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a PDF or Word document",
        )

    upload_directory = Path("uploads/resumes")
    upload_directory.mkdir(parents=True, exist_ok=True)

    extension = Path(resume.filename or "").suffix.lower() or ".pdf"
    stored_filename = f"{uuid4().hex}{extension}"
    stored_path = upload_directory / stored_filename

    file_contents = resume.file.read()
    stored_path.write_bytes(file_contents)

    application = Application(
        student_id=current_student.id,
        job_id=job_id,
        resume_path=str(stored_path),
        status="Pending",
    )

    db.add(application)
    db.commit()
    db.refresh(application)

    return application


@router.get(
    "/company",
    response_model=list[ApplicationResponse],
)
def get_company_applications(
    current_company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
) -> list[Application]:
    applications = db.scalars(
        select(Application)
        .join(Job, Application.job_id == Job.id)
        .where(Job.company_id == current_company.id)
        .order_by(Application.applied_at.desc())
    ).all()

    return list(applications)


@router.patch(
    "/{application_id}/status",
    response_model=ApplicationResponse,
)
def update_application_status(
    application_id: int,
    data: ApplicationStatusUpdate,
    current_company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
) -> Application:
    application = db.scalar(
        select(Application)
        .join(Job, Application.job_id == Job.id)
        .where(
            Application.id == application_id,
            Job.company_id == current_company.id,
        )
    )

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found for this company",
        )

    application.status = data.status
    db.commit()
    db.refresh(application)

    return application