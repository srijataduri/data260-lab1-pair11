from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError

from .dependencies import get_current_session
from .mongo import get_mongo, log_activity, next_id
from .schemas import (
    CompanyLogin,
    CompanyResponse,
    CompanySignup,
    CompanyTokenResponse,
    StudentLogin,
    StudentResponse,
    StudentSignup,
    TokenResponse,
)
from .security import create_session, delete_session, hash_password, verify_password

router = APIRouter(
    prefix="/auth",
    tags=["authentication"],
)

EMAIL_TAKEN = {
    "students": "A student with this email already exists",
    "companies": "A company with this email already exists",
}


def _insert_account(collection: str, doc: dict) -> dict:
    """Insert a new student/company. The unique email index is the real guard:
    two signups racing with the same email -> the second gets 409, not a duplicate."""
    db = get_mongo()
    if db[collection].find_one({"email": doc["email"]}, {"_id": 1}):
        raise HTTPException(status.HTTP_409_CONFLICT, EMAIL_TAKEN[collection])

    doc["id"] = next_id(collection)
    doc["created_at"] = datetime.now(timezone.utc)
    try:
        db[collection].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, EMAIL_TAKEN[collection])
    doc.pop("_id", None)
    return doc


def _check_login(collection: str, email: str, password: str) -> dict:
    user = get_mongo()[collection].find_one({"email": email.strip().lower()}, {"_id": 0})
    if not user or not verify_password(password, user["password_hash"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return user


@router.post("/student/signup", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
def student_signup(data: StudentSignup) -> dict:
    student = _insert_account(
        "students",
        {
            "name": data.name,
            "email": data.email,
            "password_hash": hash_password(data.password),   # bcrypt
            "college_name": data.college_name,
            "city": None, "state": None, "country": "United States",
            "career_objective": None, "degree": None, "major": None,
            "graduation_year": None, "cgpa": None, "experience": None,
            "phone": None, "skillset": None, "profile_picture_url": None,
        },
    )
    log_activity("student", student["id"], "signup")
    return student


@router.post("/student/login", response_model=TokenResponse)
def student_login(data: StudentLogin) -> TokenResponse:
    student = _check_login("students", data.email, data.password)
    token = create_session("student", student["id"])
    log_activity("student", student["id"], "login")
    return TokenResponse(access_token=token, token_type="bearer", student=student)


@router.post("/company/signup", response_model=CompanyResponse, status_code=status.HTTP_201_CREATED)
def company_signup(data: CompanySignup) -> dict:
    company = _insert_account(
        "companies",
        {
            "name": data.name,
            "email": data.email,
            "password_hash": hash_password(data.password),
            "location": data.location,
            "description": data.description,
            "contact_information": data.contact_information,
            "profile_picture_url": None,
        },
    )
    log_activity("company", company["id"], "signup")
    return company


@router.post("/company/login", response_model=CompanyTokenResponse)
def company_login(data: CompanyLogin) -> CompanyTokenResponse:
    company = _check_login("companies", data.email, data.password)
    token = create_session("company", company["id"])
    log_activity("company", company["id"], "login")
    return CompanyTokenResponse(access_token=token, token_type="bearer", company=company)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(session: dict = Depends(get_current_session)) -> None:
    """New in Lab 2: ends the server-side session, so the old token stops working."""
    delete_session(session["session_id"])
    log_activity(session["user_type"], session["user_id"], "logout")
