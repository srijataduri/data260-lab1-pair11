from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .database import get_db
from .dependencies import get_current_company, get_current_student
from .models import Event, EventRegistration
from .schemas import (
    EventCreate,
    EventRegistrationResponse,
    EventResponse,
    EventUpdate,
)

router = APIRouter(prefix="/events", tags=["events"])


@router.post(
    "",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_event(
    data: EventCreate,
    company=Depends(get_current_company),
    db: Session = Depends(get_db),
):
    event = Event(
        company_id=company.id,
        name=data.name,
        description=data.description,
        event_date=data.event_date,
        event_time=data.event_time,
        location=data.location,
        eligibility=data.eligibility,
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    return event


@router.get(
    "/company",
    response_model=list[EventResponse],
)
def get_company_events(
    company=Depends(get_current_company),
    db: Session = Depends(get_db),
):
    query = (
        select(Event)
        .where(Event.company_id == company.id)
        .order_by(Event.event_date.asc(), Event.id.asc())
    )

    return list(db.scalars(query).all())


@router.put(
    "/{event_id}",
    response_model=EventResponse,
)
def update_company_event(
    event_id: int,
    data: EventUpdate,
    company=Depends(get_current_company),
    db: Session = Depends(get_db),
):
    event = db.scalar(
        select(Event).where(
            Event.id == event_id,
            Event.company_id == company.id,
        )
    )

    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    update_data = data.model_dump(exclude_unset=True)

    for field_name, field_value in update_data.items():
        setattr(event, field_name, field_value)

    db.commit()
    db.refresh(event)

    return event


@router.delete("/{event_id}")
def delete_company_event(
    event_id: int,
    company=Depends(get_current_company),
    db: Session = Depends(get_db),
):
    event = db.scalar(
        select(Event).where(
            Event.id == event_id,
            Event.company_id == company.id,
        )
    )

    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    existing_registration = db.scalar(
        select(EventRegistration.id)
        .where(EventRegistration.event_id == event_id)
        .limit(1)
    )

    if existing_registration:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete an event with existing registrations",
        )

    db.delete(event)
    db.commit()

    return {
        "message": "Event deleted successfully",
        "event_id": event_id,
    }


@router.get("", response_model=list[EventResponse])
def list_events(
    q: str | None = Query(default=None),
    location: str | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Event)

    if q:
        search = f"%{q}%"
        query = query.where(
            or_(
                Event.name.ilike(search),
                Event.description.ilike(search),
                Event.location.ilike(search),
                Event.eligibility.ilike(search),
            )
        )

    if location:
        query = query.where(Event.location.ilike(f"%{location}%"))

    if from_date:
        query = query.where(Event.event_date >= from_date)

    if to_date:
        query = query.where(Event.event_date <= to_date)

    query = query.order_by(Event.event_date.asc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    return db.scalars(query).all()


@router.get("/{event_id}", response_model=EventResponse)
def get_event(
    event_id: int,
    db: Session = Depends(get_db),
):
    event = db.get(Event, event_id)

    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    return event


@router.post(
    "/{event_id}/register",
    response_model=EventRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_for_event(
    event_id: int,
    student=Depends(get_current_student),
    db: Session = Depends(get_db),
):
    event = db.get(Event, event_id)

    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    existing = db.scalar(
        select(EventRegistration).where(
            EventRegistration.student_id == student.id,
            EventRegistration.event_id == event_id,
        )
    )

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student is already registered for this event",
        )

    registration = EventRegistration(
        student_id=student.id,
        event_id=event_id,
    )

    db.add(registration)
    db.commit()
    db.refresh(registration)

    return registration


@router.get(
    "/{event_id}/registrations",
    response_model=list[EventRegistrationResponse],
)
def get_event_registrations(
    event_id: int,
    company=Depends(get_current_company),
    db: Session = Depends(get_db),
):
    event = db.get(Event, event_id)

    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    if event.company_id != company.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view registrations for your own events",
        )

    query = select(EventRegistration).where(
        EventRegistration.event_id == event_id
    )

    return db.scalars(query).all()