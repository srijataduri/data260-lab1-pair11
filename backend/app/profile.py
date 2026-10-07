from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .database import get_db
from .dependencies import get_current_company, get_current_student
from .models import Company, Student
from .schemas import (
    CompanyProfileResponse,
    CompanyProfileUpdate,
    StudentProfileResponse,
    StudentProfileUpdate,
)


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


@router.get(
    "/company/me/profile",
    response_model=CompanyProfileResponse,
)
def get_company_profile(
    current_company: Company = Depends(get_current_company),
) -> Company:
    return current_company


@router.put(
    "/company/me/profile",
    response_model=CompanyProfileResponse,
)
def update_company_profile(
    data: CompanyProfileUpdate,
    current_company: Company = Depends(get_current_company),
    db: Session = Depends(get_db),
) -> Company:
    updates = data.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(current_company, field, value)

    db.commit()
    db.refresh(current_company)

    return current_company