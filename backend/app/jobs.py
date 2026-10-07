from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .database import get_db
from .models import Job
from .schemas import JobResponse


router = APIRouter(
    prefix="/jobs",
    tags=["jobs"],
)


@router.get(
    "",
    response_model=list[JobResponse],
)
def search_jobs(
    q: str | None = Query(default=None, description="Search title, description, or skills"),
    location: str | None = None,
    category: str | None = None,
    min_salary: Decimal | None = Query(default=None, ge=0),
    max_salary: Decimal | None = Query(default=None, ge=0),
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