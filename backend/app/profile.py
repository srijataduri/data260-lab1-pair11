from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .database import get_db
from .dependencies import get_current_student
from .models import Student
from .schemas import StudentProfileResponse, StudentProfileUpdate


router = APIRouter(
    prefix="/students",
    tags=["student profile"],
)


@router.get(
    "/me/profile",
    response_model=StudentProfileResponse,
)
def get_student_profile(
    current_student: Student = Depends(get_current_student),
) -> Student:
    return current_student


@router.put(
    "/me/profile",
    response_model=StudentProfileResponse,
)
def update_student_profile(
    data: StudentProfileUpdate,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> Student:
    updates = data.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(current_student, field, value)

    db.commit()
    db.refresh(current_student)

    return current_student