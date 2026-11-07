from fastapi import APIRouter, Depends, Query
from pymongo import ASCENDING

from .dependencies import get_current_company
from .mongo import contains, get_mongo
from .schemas import StudentBrowseResponse

router = APIRouter(
    prefix="/students",
    tags=["student search"],
)

# Never read the password hash out of the database for this route
PUBLIC_FIELDS = {"_id": 0, "password_hash": 0}


@router.get("", response_model=list[StudentBrowseResponse])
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
    current_company: dict = Depends(get_current_company),   # companies only
) -> list[dict]:
    query: dict = {}

    if q:
        query["$or"] = [
            {"name": contains(q)},
            {"major": contains(q)},
            {"skillset": contains(q)},
            {"career_objective": contains(q)},
        ]
    if city:
        query["city"] = contains(city)
    if major:
        query["major"] = contains(major)
    if skill:
        query["skillset"] = contains(skill)

    cursor = (
        get_mongo().students.find(query, PUBLIC_FIELDS)
        .sort([("name", ASCENDING), ("id", ASCENDING)])
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return list(cursor)
