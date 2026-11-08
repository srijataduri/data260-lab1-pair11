from decimal import Decimal

from fastapi import APIRouter, Depends
from pymongo import ReturnDocument

from .dependencies import get_current_company, get_current_student
from .mongo import get_mongo, log_activity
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


def _apply_update(collection: str, user_id: int, updates: dict) -> dict:
    """$set only the fields the client sent (same as Lab 1's exclude_unset),
    and return the document after the change."""
    # BSON has no Decimal (cgpa comes in as Decimal from the schema)
    updates = {k: float(v) if isinstance(v, Decimal) else v for k, v in updates.items()}
    if not updates:
        return get_mongo()[collection].find_one({"id": user_id}, {"_id": 0})
    return get_mongo()[collection].find_one_and_update(
        {"id": user_id},
        {"$set": updates},
        projection={"_id": 0},
        return_document=ReturnDocument.AFTER,
    )


@router.get("/me/profile", response_model=StudentProfileResponse)
def get_student_profile(current_student: dict = Depends(get_current_student)) -> dict:
    return current_student


@router.put("/me/profile", response_model=StudentProfileResponse)
def update_student_profile(
    data: StudentProfileUpdate,
    current_student: dict = Depends(get_current_student),
) -> dict:
    updates = data.model_dump(exclude_unset=True)
    student = _apply_update("students", current_student["id"], updates)
    log_activity("student", student["id"], "profile_updated", fields=sorted(updates))
    return student


@router.get("/company/me/profile", response_model=CompanyProfileResponse)
def get_company_profile(current_company: dict = Depends(get_current_company)) -> dict:
    return current_company


@router.put("/company/me/profile", response_model=CompanyProfileResponse)
def update_company_profile(
    data: CompanyProfileUpdate,
    current_company: dict = Depends(get_current_company),
) -> dict:
    updates = data.model_dump(exclude_unset=True)
    company = _apply_update("companies", current_company["id"], updates)
    log_activity("company", company["id"], "profile_updated", fields=sorted(updates))
    return company
