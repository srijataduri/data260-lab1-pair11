from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo import ASCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from .dependencies import get_current_company, get_current_student
from .events_bus import publish
from .mongo import contains, get_mongo, log_activity, next_id, to_bson
from .schemas import EventCreate, EventRegistrationResponse, EventResponse, EventUpdate

router = APIRouter(prefix="/events", tags=["events"])

NO_ID = {"_id": 0}
ALREADY_REGISTERED = "Student is already registered for this event"


def _event_not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")


@router.post("", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
def create_event(data: EventCreate, company: dict = Depends(get_current_company)) -> dict:
    event = to_bson(data.model_dump())
    event["id"] = next_id("events")
    event["company_id"] = company["id"]

    get_mongo().events.insert_one(event)
    event.pop("_id", None)
    log_activity("company", company["id"], "event_created", event_id=event["id"])
    return event


@router.get("/company", response_model=list[EventResponse])
def get_company_events(company: dict = Depends(get_current_company)) -> list[dict]:
    cursor = get_mongo().events.find({"company_id": company["id"]}, NO_ID).sort(
        [("event_date", ASCENDING), ("id", ASCENDING)]
    )
    return list(cursor)


@router.put("/{event_id}", response_model=EventResponse)
def update_company_event(
    event_id: int,
    data: EventUpdate,
    company: dict = Depends(get_current_company),
) -> dict:
    updates = to_bson(data.model_dump(exclude_unset=True))
    owner_filter = {"id": event_id, "company_id": company["id"]}

    if not updates:
        event = get_mongo().events.find_one(owner_filter, NO_ID)
    else:
        event = get_mongo().events.find_one_and_update(
            owner_filter, {"$set": updates}, projection=NO_ID,
            return_document=ReturnDocument.AFTER,
        )
    if not event:
        raise _event_not_found()
    return event


@router.delete("/{event_id}")
def delete_company_event(event_id: int, company: dict = Depends(get_current_company)) -> dict:
    db = get_mongo()
    owner_filter = {"id": event_id, "company_id": company["id"]}

    if not db.events.find_one(owner_filter, {"_id": 1}):
        raise _event_not_found()
    if db.event_registrations.find_one({"event_id": event_id}, {"_id": 1}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete an event with existing registrations",
        )

    db.events.delete_one(owner_filter)
    log_activity("company", company["id"], "event_deleted", event_id=event_id)
    return {"message": "Event deleted successfully", "event_id": event_id}


@router.get("", response_model=list[EventResponse])
def list_events(
    q: str | None = Query(default=None),
    location: str | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> list[dict]:
    query: dict = {}

    if q:
        query["$or"] = [
            {"name": contains(q)},
            {"description": contains(q)},
            {"location": contains(q)},
            {"eligibility": contains(q)},
        ]
    if location:
        query["location"] = contains(location)

    # event_date is stored as "YYYY-MM-DD", so string comparison = date comparison
    date_range: dict = {}
    if from_date:
        date_range["$gte"] = from_date.isoformat()
    if to_date:
        date_range["$lte"] = to_date.isoformat()
    if date_range:
        query["event_date"] = date_range

    cursor = (
        get_mongo().events.find(query, NO_ID)
        .sort("event_date", ASCENDING)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return list(cursor)


@router.get("/{event_id}", response_model=EventResponse)
def get_event(event_id: int) -> dict:
    event = get_mongo().events.find_one({"id": event_id}, NO_ID)
    if not event:
        raise _event_not_found()
    return event


@router.post("/{event_id}/register", response_model=EventRegistrationResponse,
             status_code=status.HTTP_201_CREATED)
def register_for_event(event_id: int, student: dict = Depends(get_current_student)) -> dict:
    db = get_mongo()

    if not db.events.find_one({"id": event_id}, {"_id": 1}):
        raise _event_not_found()
    if db.event_registrations.find_one({"student_id": student["id"], "event_id": event_id}, {"_id": 1}):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=ALREADY_REGISTERED)

    registration = {
        "id": next_id("event_registrations"),
        "student_id": student["id"],
        "event_id": event_id,
        "registered_at": datetime.now(timezone.utc),
    }
    try:
        db.event_registrations.insert_one(registration)
    except DuplicateKeyError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=ALREADY_REGISTERED)

    registration.pop("_id", None)
    log_activity("student", student["id"], "event_registered", event_id=event_id)
    publish("event.registration_created", registration["id"],
            {"registration_id": registration["id"], "event_id": event_id, "student_id": student["id"]})
    return registration


@router.get("/{event_id}/registrations", response_model=list[EventRegistrationResponse])
def get_event_registrations(event_id: int, company: dict = Depends(get_current_company)) -> list[dict]:
    event = get_mongo().events.find_one({"id": event_id}, {"company_id": 1})
    if not event:
        raise _event_not_found()
    if event["company_id"] != company["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view registrations for your own events",
        )
    return list(get_mongo().event_registrations.find({"event_id": event_id}, NO_ID))
