from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .models import Student
from .schemas import (
    StudentLogin,
    StudentResponse,
    StudentSignup,
    TokenResponse,
)
from .security import (
    create_access_token,
    hash_password,
    verify_password,
)


router = APIRouter(
    prefix="/auth",
    tags=["authentication"],
)


@router.post(
    "/student/signup",
    response_model=StudentResponse,
    status_code=status.HTTP_201_CREATED,
)
def student_signup(
    data: StudentSignup,
    db: Session = Depends(get_db),
) -> Student:
    existing_student = db.scalar(
        select(Student).where(Student.email == data.email)
    )

    if existing_student:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this email already exists",
        )

    student = Student(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        college_name=data.college_name,
    )

    db.add(student)
    db.commit()
    db.refresh(student)

    return student


@router.post(
    "/student/login",
    response_model=TokenResponse,
)
def student_login(
    data: StudentLogin,
    db: Session = Depends(get_db),
) -> TokenResponse:
    email = data.email.strip().lower()

    student = db.scalar(
        select(Student).where(Student.email == email)
    )

    if not student or not verify_password(
        data.password,
        student.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(f"student:{student.id}")

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        student=student,
    )