from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .database import get_db
from .dependencies import get_current_company
from .models import Student
from .schemas import StudentBrowseResponse


router = APIRouter(
    prefix="/students",
    tags=["student search"],
)


@router.get(
    "",
    response_model=list[StudentBrowseResponse],
)
def search_students(
    q: str | None = Query(
        default=None,
        description="Search student name, major, skills, or career objective",
    ),
    city: str | None = None,
    major: str | None = None,
    skill: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_company=Depends(get_current_company),
    db: Session = Depends(get_db),
) -> list[Student]:
    statement = select(Student)

    if q:
        search_text = f"%{q}%"
        statement = statement.where(
            or_(
                Student.name.ilike(search_text),
                Student.major.ilike(search_text),
                Student.skillset.ilike(search_text),
                Student.career_objective.ilike(search_text),
            )
        )

    if city:
        statement = statement.where(
            Student.city.ilike(f"%{city}%")
        )

    if major:
        statement = statement.where(
            Student.major.ilike(f"%{major}%")
        )

    if skill:
        statement = statement.where(
            Student.skillset.ilike(f"%{skill}%")
        )

    statement = statement.order_by(
        Student.name.asc(),
        Student.id.asc(),
    )

    statement = statement.offset(
        (page - 1) * page_size
    ).limit(page_size)

    return list(db.scalars(statement).all())