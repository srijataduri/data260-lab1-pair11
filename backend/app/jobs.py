from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from typing import Optional
from decimal import Decimal

from .database import get_db
from .dependencies import get_current_company
from .models import Application, Job
from .schemas import JobCreate, JobResponse, JobUpdate


router = APIRouter(
    prefix="/jobs",
    tags=["jobs"],
)

@router.post(
    "",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_job(
    data: JobCreate,
    current_company=Depends(get_current_company),
    db: Session = Depends(get_db),
) -> Job:
    job = Job(
        company_id=current_company.id,
        title=data.title,
        posting_date=data.posting_date or date.today(),
        deadline=data.deadline,
        location=data.location,
        salary=data.salary,
        description=data.description,
        category=data.category,
        skills=data.skills,
        is_remote=data.is_remote,
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    return job


@router.get(
    "/company",
    response_model=list[JobResponse],
)
def get_company_jobs(
    current_company=Depends(get_current_company),
    db: Session = Depends(get_db),
) -> list[Job]:
    statement = (
        select(Job)
        .where(Job.company_id == current_company.id)
        .order_by(Job.created_at.desc(), Job.id.desc())
    )

    return list(db.scalars(statement).all())


@router.put(
    "/{job_id}",
    response_model=JobResponse,
)
def update_company_job(
    job_id: int,
    data: JobUpdate,
    current_company=Depends(get_current_company),
    db: Session = Depends(get_db),
) -> Job:
    job = db.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.company_id == current_company.id,
        )
    )

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    update_data = data.model_dump(exclude_unset=True)

    for field_name, field_value in update_data.items():
        setattr(job, field_name, field_value)

    db.commit()
    db.refresh(job)

    return job


@router.delete(
    "/{job_id}",
)
def delete_company_job(
    job_id: int,
    current_company=Depends(get_current_company),
    db: Session = Depends(get_db),
) -> dict:
    job = db.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.company_id == current_company.id,
        )
    )

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    existing_application = db.scalar(
        select(Application.id)
        .where(Application.job_id == job_id)
        .limit(1)
    )

    if existing_application:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a job with existing applications",
        )

    db.delete(job)
    db.commit()

    return {
        "message": "Job deleted successfully",
        "job_id": job_id,
    }

@router.get(
    "",
    response_model=list[JobResponse],
)
def search_jobs(
    q: str | None = Query(default=None, description="Search title, description, or skills"),
    location: str | None = None,
    category: str | None = None,
    min_salary: Optional[Decimal] = Query(default=None, ge=0),
    max_salary: Optional[Decimal] = Query(default=None, ge=0),
    is_remote: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[Job]:
    statement = select(Job)

    if q:
        search_text = f"%{q}%"
        statement = statement.where(
            or_(
                Job.title.ilike(search_text),
                Job.description.ilike(search_text),
                Job.skills.ilike(search_text),
            )
        )

    if location:
        statement = statement.where(
            Job.location.ilike(f"%{location}%")
        )

    if category:
        statement = statement.where(
            Job.category.ilike(f"%{category}%")
        )

    if min_salary is not None:
        statement = statement.where(Job.salary >= min_salary)

    if max_salary is not None:
        statement = statement.where(Job.salary <= max_salary)

    if is_remote is not None:
        statement = statement.where(Job.is_remote == is_remote)

    statement = statement.order_by(
        Job.posting_date.desc(),
        Job.id.desc(),
    )

    statement = statement.offset(
        (page - 1) * page_size
    ).limit(page_size)

    return list(db.scalars(statement).all())


@router.get(
    "/{job_id}",
    response_model=JobResponse,
)
def get_job_details(
    job_id: int,
    db: Session = Depends(get_db),
) -> Job:
    job = db.scalar(
        select(Job).where(Job.id == job_id)
    )

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    return job