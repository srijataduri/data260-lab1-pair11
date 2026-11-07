"""Saved jobs and events (Lab 2). Part of the student service.

New endpoints, because in Lab 2 the assistant no longer writes to the
database itself: its save_job_or_event tool calls POST /students/me/saved
with the student's own token. The frontend's saved-items Redux slice
uses the same endpoints.
"""

from datetime import datetime
from datetime import timezone as tz
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError

from .dependencies import get_current_student
from .mongo import get_mongo, log_activity, next_id

router = APIRouter(prefix="/students/me/saved", tags=["saved items"])

NO_ID = {"_id": 0}
# item_type -> (collection, field shown to the user)
ITEM_SOURCES = {"job": ("jobs", "title"), "event": ("events", "name")}


class SavedItemCreate(BaseModel):
    item_type: Literal["job", "event"]
    item_id: int


class SavedItemResponse(BaseModel):
    id: int
    student_id: int
    item_type: str
    item_id: int
    label: str | None = None      # job title / event name, for display
    saved_at: datetime


@router.get("", response_model=list[SavedItemResponse])
def list_saved(student: dict = Depends(get_current_student)) -> list[dict]:
    cursor = get_mongo().saved_items.find({"student_id": student["id"]}, NO_ID)
    return list(cursor.sort("saved_at", DESCENDING))


@router.post("", response_model=SavedItemResponse, status_code=status.HTTP_201_CREATED)
def save_item(data: SavedItemCreate, student: dict = Depends(get_current_student)) -> dict:
    db = get_mongo()
    collection, label_field = ITEM_SOURCES[data.item_type]

    item = db[collection].find_one({"id": data.item_id}, {label_field: 1})
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No {data.item_type} with id {data.item_id}")

    saved = {
        "id": next_id("saved_items"),
        "student_id": student["id"],          # always from the session, never from the body
        "item_type": data.item_type,
        "item_id": data.item_id,
        "label": item.get(label_field),
        "saved_at": datetime.now(tz.utc),
    }
    try:
        db.saved_items.insert_one(saved)
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, f"'{saved['label']}' is already saved")

    saved.pop("_id", None)
    log_activity("student", student["id"], "item_saved", item_type=data.item_type, item_id=data.item_id)
    return saved


@router.delete("/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
def unsave_item(saved_id: int, student: dict = Depends(get_current_student)) -> None:
    result = get_mongo().saved_items.delete_one({"id": saved_id, "student_id": student["id"]})
    if result.deleted_count == 0:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Saved item not found")
