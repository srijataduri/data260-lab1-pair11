"""The five required tools (Lab 1 Part B).

CONTRACT -- every tool obeys all of these, no exceptions:
  * takes student_id as its FIRST positional arg, injected by the server,
    and NEVER declares it in its JSON schema
  * returns a str in every case, including no-match and error cases
  * never raises (the @safe_tool decorator is the backstop, not the plan)
  * every returned item carries its id, so follow-up turns and
    get_job_details can refer back to it
  * long result lists are truncated (MAX_RESULTS) with a "... N more" line


"""

from __future__ import annotations
from datetime import date, datetime

import functools
from typing import Any, Callable

from sqlalchemy.orm import Session
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from . import prompts

from .. import models
from ..models import Event, StudentPreference
from ..models_assistant import SavedEvent, SavedJob

MAX_RESULTS = 5

CATEGORIES = ["full time", "part time", "on campus", "internship"]


def safe_tool(fn: Callable[..., str]) -> Callable[..., str]:
    """Last-resort guard: a tool must never raise into the agent loop."""

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> str:
        try:
            result = fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - deliberate catch-all
            return f"The tool {fn.__name__} failed: {type(exc).__name__}: {exc}"
        return result if isinstance(result, str) else str(result)

    return wrapper


# --------------------------------------------------------------------------
# JSON schemas handed to the model.
# Each one needs: plain-English description, WHEN TO USE IT, typed params,
# and a description per parameter. student_id never appears here.
# --------------------------------------------------------------------------

TOOL_SCHEMAS: list[dict[str, Any]] = [
    # TODO(xu): get_student_preferences  (no parameters)
    {
    "type": "function",
    "function": {
        "name": "get_student_preferences",
        "description": (
            "Return the signed-in student's saved job and event preferences "
            "(preferred categories, cities, skills, event types). "
            "Call this FIRST whenever the student's request depends on their "
            "own situation - phrases like 'my city', 'for me', 'suitable for "
            "me' - before calling any search tool. "
            "Takes no arguments; the student's identity comes from the session."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
},
    # TODO(xu): search_jobs       (title, company, category, city, min_salary, skills, deadline_before)
    {
    "type": "function",
    "function": {
        "name": "search_jobs",
        "description": (
            "Search the job and internship postings in the Handshake database. "
            "Use this whenever the student asks about jobs, internships, roles, "
            "openings, or a specific company. "
            "If the student's request refers to their own situation - 'my city', "
            "'for me', 'something suitable' - call get_student_preferences first "
            "and use its values to fill these filters. "
            "All filters are optional and combine with AND; pass only the ones the "
            "student actually specified or that came from their preferences. "
            "Returns a numbered list of matching postings with their id, title, "
            "company, location, category, salary and deadline, or a message saying "
            "no postings match."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": (
                        "Words to match inside the job title, e.g. 'data science', "
                        "'backend engineer'. Partial matches are allowed."
                    ),
                },
                "company": {
                    "type": "string",
                    "description": (
                        "Company name to match. Use this when the student names an "
                        "employer. Do not guess a company name the student did not "
                        "mention."
                    ),
                },
                "category": {
                    "type": "string",
                    "enum": ["full time", "part time", "on campus", "internship"],
                    "description": (
                        "Employment type. Use 'internship' when the student says "
                        "internship or intern role."
                    ),
                },
                "city": {
                    "type": "string",
                    "description": (
                        "City the job is located in. The only cities in this "
                        "database are Santa Clara, Sunnyvale and Cupertino. For "
                        "remote work use the 'remote' filter instead of this one."
                    ),
                },
                "remote": {
                    "type": "boolean",
                    "description": (
                        "Set to true to return only remote postings. Use it when "
                        "the student says remote, work from home, or anywhere."
                    ),
                },
                "min_salary": {
                    "type": "number",
                    "description": (
                       "Minimum salary in US dollars, matching the salary figures stored "
                        "with each posting. Only pass a number the student stated, or a "
                        "higher threshold when they ask for better paying roles."
                    ),
                },
                "skills": {
                    "type": "string",
                    "description": (
                        "Comma-separated skills the posting should require, e.g. "
                        "'Python, Machine Learning'. Matches if the posting lists "
                        "any one of them."
                    ),
                },
                "deadline_before": {
                    "type": "string",
                    "description": (
                        "Only return postings whose application deadline is on or "
                        "before this date, formatted YYYY-MM-DD."
                    ),
                },
            },
            "required": [],
        },
    },
},
    # TODO(xu): get_job_details   (job_id)
    {
   "type": "function",
        "function": {
            "name": "get_job_details",
            "description": (
                "Return the full details of one job posting: title, company name, "
                "company location and description, job description, salary, "
                "category, required skills, posting date and application deadline. "
                "Use this only after search_jobs has returned a posting and the "
                "student asks for more information about one of them, for example "
                "'tell me more about the second one'. "
                "You must take the job_id from a previous search_jobs result. "
                "Never guess a job_id. If you do not have one, call search_jobs "
                "first. Returns an error message if the id does not exist."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "job_id": {
                        "type": "integer",
                        "description": (
                            "The numeric id of the job posting, exactly as it "
                            "appeared in a previous search_jobs result."
                        ),
                    },
                },
                "required": ["job_id"],
            },
        },
},
    # TODO(xu): search_events     (name, city, major, date_from, date_to)
        {
        "type": "function",
        "function": {
            "name": "search_events",
            "description": (
                "Search upcoming career events posted by companies: career fairs, "
                "information sessions, tech talks, resume workshops and mock "
                "interview nights. These are events a student attends, not job "
                "postings - use search_jobs for jobs. "
                "Use this when the student asks about events, fairs, sessions, "
                "workshops or talks. "
                "Relative dates must be converted to actual dates before calling: "
                "'next month' means the first to the last day of the month after "
                "the current one. "
                "All filters are optional and combine with AND. "
                "Returns a short list of matching events with their id, name, date, "
                "time, location and eligibility, in increasing date order, or a "
                "message saying no events match."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": (
                            "Words to match inside the event name, e.g. 'career "
                            "fair', 'resume'. Partial matches are allowed."
                        ),
                    },
                    "city": {
                        "type": "string",
                        "description": (
                            "City the event is held in. The only cities in this "
                            "database are Santa Clara, Sunnyvale and Cupertino."
                        ),
                    },
                    "major": {
                        "type": "string",
                        "description": (
                            "Return only events open to this major, e.g. 'Computer "
                            "Science'. Use the full major name, not an "
                            "abbreviation like CS."
                        ),
                    },
                    "date_from": {
                        "type": "string",
                        "description": (
                            "Earliest event date to include, formatted YYYY-MM-DD. "
                            "Omit to include every upcoming event."
                        ),
                    },
                    "date_to": {
                        "type": "string",
                        "description": (
                            "Latest event date to include, formatted YYYY-MM-DD."
                        ),
                    },
                },
                "required": [],
            },
        },
    },

    # TODO(xu): save_job_or_event (item_type: job|event, item_id)
    {
        "type": "function",
        "function": {
            "name": "save_job_or_event",
            "description": (
                "Save a job posting or an event to the signed-in student's saved "
                "list, so they can come back to it later. "
                "Use this only when the student explicitly asks to save, bookmark "
                "or keep something. "
                "This tool changes the student's data, so it requires the student's "
                "confirmation before it runs. If the student declines, accept that "
                "answer, tell them nothing was saved, and do not call this tool "
                "again for the same item. "
                "Take the id from a previous search result; never guess one. "
                "Returns a confirmation message, or an error message if the item "
                "does not exist or was already saved."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "item_type": {
                        "type": "string",
                        "enum": ["job", "event"],
                        "description": (
                            "Whether the id refers to a job posting or to an event."
                        ),
                    },
                    "item_id": {
                        "type": "integer",
                        "description": (
                            "The numeric id of the job or event, exactly as it "
                            "appeared in a previous search result."
                        ),
                    },
                },
                "required": ["item_type", "item_id"],
            },
        },
    },
]


# --------------------------------------------------------------------------
# Implementations
# --------------------------------------------------------------------------

def _as_bool(value: Any) -> bool | None:
    """Models often send booleans as strings. Accept both."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1"}


def _as_number(value: Any) -> float | None:
    """Accept 4000, '4000', '$4000/month'."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    digits = "".join(c for c in str(value) if c.isdigit() or c == ".")
    return float(digits) if digits else None


def _single_value(field: str, value: str, tool: str) -> str | None:
    """These filters match ONE value against one column with LIKE, so a
    comma-joined list ("Santa Clara, Sunnyvale") silently matches nothing and
    the model reports "no results" for a query that does have matches.
    Reject the list instead, so the failure is visible and recoverable."""
    if "," in value or " and " in value.lower():
        return (
            f"'{value}' is not a valid {field}: this filter takes a single "
            f"value, not a list. Call {tool} once per {field}, or leave "
            f"{field} out to search all of them."
        )
    return None




@safe_tool
def get_student_preferences(student_id: int, db: Session) -> str:
    row = db.scalar(
        select(StudentPreference).where(
            StudentPreference.student_id == student_id
        )
    )
    student = db.get(models.Student, student_id)
    profile_city = student.city if student else None

    if row is None:
        message = "This student has NO saved preferences."
        if profile_city:
            message += f" Their profile city is {profile_city}."
        message += (
            " Ask the student what they are looking for, or search with the"
            " filters they gave you in the conversation."
        )
        return message

    parts = []
    if row.preferred_categories:
        parts.append(f"job categories: {row.preferred_categories}")
    if row.preferred_cities:
        parts.append(f"cities: {row.preferred_cities}")
    if row.preferred_skills:
        parts.append(f"skills: {row.preferred_skills}")
    if row.minimum_salary is not None:
        parts.append(f"minimum salary: ${row.minimum_salary:,.0f}")
  

    if not parts:
        return (
            "This student has a preferences record but every field is empty,"
            " so treat it as NO saved preferences."
        )

    summary = "Saved preferences - " + "; ".join(parts) + "."
    if profile_city:
        summary += f" Profile city: {profile_city}."
    return summary

@safe_tool
def get_job_details(
    student_id: int,
    db: Session,
    job_id: Any = None,
    **unknown: Any,
) -> str:
    target = _as_int(job_id)
    if target is None:
        return (
            f"'{job_id}' is not a valid numeric job id. Take the id from a "
            "previous search_jobs result and call get_job_details again."
        )

    row = db.execute(
        select(models.Job, models.Company)
        .join(models.Company, models.Job.company_id == models.Company.id)
        .where(models.Job.id == target)
    ).first()

    if row is None:
        return (
            f"No job posting with id {target} exists in the database. "
            "Nothing was returned. Call search_jobs to get valid ids; do not "
            "describe a posting that was not returned by a tool."
        )

    job, company = row

    others = db.scalars(
        select(models.Job)
        .where(
            models.Job.company_id == company.id,
            models.Job.id != job.id,
            models.Job.deadline >= date.today(),
        )
        .order_by(models.Job.posting_date.desc())
        .limit(3)
    ).all()

    salary = f"${job.salary:,.0f}" if job.salary is not None else "not stated"
    location = "Remote" if job.is_remote else job.location
    days_left = (job.deadline - date.today()).days

    record = [
        f"id: {job.id}",
        f"title: {job.title}",
        f"company: {company.name}",
        f"company location: {company.location}",
        f"company contact: {company.contact_information or 'not stated'}",
        f"job location: {location}",
        f"category: {job.category}",
        f"salary: {salary}",
        f"required skills: {job.skills or 'not stated'}",
        f"posted: {job.posting_date}",
        f"deadline: {job.deadline} ({days_left} days from today)",
        f"job description: {job.description}",
        f"company description: {company.description or 'not stated'}",
    ]
    if others:
        recent = "; ".join(
            f"id={o.id} {o.title} (posted {o.posting_date})" for o in others
        )
        record.append(f"other current postings by this company: {recent}")
    else:
        record.append("other current postings by this company: none")

    footer = (
        "If the student wants to keep this posting, ask them whether to save "
        "it, then call save_job_or_event with item_type='job'."
    )
    if unknown:
        footer += f" (Ignored unknown arguments: {', '.join(unknown)}.)"

    return "\n".join(
        [
            f"Details for job id {job.id}:",
            prompts.wrap_untrusted("jobs and companies tables", "\n".join(record)),
            footer,
        ]
    )




@safe_tool
def search_jobs(
    student_id: int,
    db: Session,
    title: str | None = None,
    company: str | None = None,
    category: str | None = None,
    city: str | None = None,
    remote: Any = None,
    min_salary: Any = None,
    skills: str | None = None,
    deadline_before: str | None = None,
    **unknown: Any,
) -> str:
    stmt = select(models.Job, models.Company.name).join(
        models.Company, models.Job.company_id == models.Company.id
    )
    applied: list[str] = []

    for _field, _value in (("title", title), ("company", company), ("city", city)):
        if _value:
            _problem = _single_value(_field, str(_value), "search_jobs")
            if _problem:
                return _problem

    if title:
        stmt = stmt.where(models.Job.title.ilike(f"%{title}%"))
        applied.append(f"title~{title}")

    if company:
        stmt = stmt.where(models.Company.name.ilike(f"%{company}%"))
        applied.append(f"company~{company}")

    if category:
        normalised = str(category).strip().lower()
        if normalised not in CATEGORIES:
            return (
                f"'{category}' is not a valid category. Valid values are: "
                + ", ".join(CATEGORIES)
                + ". Call search_jobs again with one of these."
            )
        # The seed writes title case ("Full Time"); match case-insensitively
        # rather than relying on the server's collation, which is only
        # case-insensitive by default and silently returns nothing under a
        # _bin or _cs collation.
        stmt = stmt.where(func.lower(models.Job.category) == normalised)
        applied.append(f"category={normalised}")

    if city:
        stmt = stmt.where(models.Job.location.ilike(f"%{city}%"))
        applied.append(f"city={city}")

    want_remote = _as_bool(remote)
    if want_remote is not None:
        stmt = stmt.where(models.Job.is_remote.is_(want_remote))
        applied.append(f"remote={want_remote}")

    floor = _as_number(min_salary)
    if floor is not None:
        stmt = stmt.where(models.Job.salary >= floor)
        applied.append(f"salary>={floor:.0f}")

    if skills:
        wanted = [s.strip() for s in str(skills).split(",") if s.strip()]
        if wanted:
            stmt = stmt.where(
                or_(*[models.Job.skills.ilike(f"%{s}%") for s in wanted])
            )
            applied.append("skills~" + "/".join(wanted))

    if deadline_before:
        try:
            cutoff = datetime.strptime(str(deadline_before), "%Y-%m-%d").date()
        except ValueError:
            return (
                f"'{deadline_before}' is not a valid date. Use the format "
                "YYYY-MM-DD and call search_jobs again."
            )
        stmt = stmt.where(models.Job.deadline <= cutoff)
        applied.append(f"deadline<={cutoff}")

    stmt = stmt.where(models.Job.deadline >= date.today())
    stmt = stmt.order_by(models.Job.deadline).limit(MAX_RESULTS + 1)
    rows = db.execute(stmt).all()

    criteria = ", ".join(applied) if applied else "no filters"
    if not rows:
        return (
            f"No job postings match ({criteria}). "
            "There is nothing in the database for this search. "
            "Tell the student no matches were found and suggest relaxing one "
            "filter. Do not invent a posting."
        )

    truncated = len(rows) > MAX_RESULTS
    lines = [f"{len(rows[:MAX_RESULTS])} job posting(s) matching {criteria}:"]
    for job, company_name in rows[:MAX_RESULTS]:
        salary = f"${job.salary:,.0f}" if job.salary is not None else "not stated"
        location = "Remote" if job.is_remote else job.location
        lines.append(
             f"- [job id {job.id}] {job.title} | {company_name} | {location} "
             f"| {job.category} | {salary} | deadline {job.deadline}"
        )
    if truncated:
        lines.append(
            f"(More than {MAX_RESULTS} postings match. Only the "
            f"{MAX_RESULTS} with the earliest deadlines are shown.)"
        )
    if unknown:
        lines.append(f"(Ignored unknown arguments: {', '.join(unknown)}.)")
    return "\n".join(lines)


def _as_int(value: Any) -> int | None:
    """Accept 7, '7', 'id=7'."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    digits = "".join(c for c in str(value) if c.isdigit())
    return int(digits) if digits else None


@safe_tool
def search_events(
    student_id: int,
    db: Session,
    name: str | None = None,
    city: str | None = None,
    major: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    **unknown: Any,
) -> str:
    stmt = select(Event, models.Company.name).join(
        models.Company, Event.company_id == models.Company.id
    )
    applied: list[str] = []

    for _field, _value in (("name", name), ("city", city), ("major", major)):
        if _value:
            _problem = _single_value(_field, str(_value), "search_events")
            if _problem:
                return _problem

    if name:
        stmt = stmt.where(Event.name.ilike(f"%{name}%"))
        applied.append(f"name~{name}")

    if city:
        stmt = stmt.where(Event.location.ilike(f"%{city}%"))
        applied.append(f"city={city}")

    if major:
        stmt = stmt.where(Event.eligibility.ilike(f"%{major}%"))
        applied.append(f"major={major}")

    for label, raw, comparison in (
        ("from", date_from, "ge"),
        ("to", date_to, "le"),
    ):
        if not raw:
            continue
        try:
            parsed = datetime.strptime(str(raw), "%Y-%m-%d").date()
        except ValueError:
            return (
                f"'{raw}' is not a valid date. Use the format YYYY-MM-DD "
                "and call search_events again."
            )
        column = Event.event_date
        stmt = stmt.where(column >= parsed if comparison == "ge" else column <= parsed)
        applied.append(f"{label} {parsed}")

    # Upcoming events only, earliest first (the assignment asks for
    # increasing date order).
    stmt = stmt.where(Event.event_date >= date.today())
    stmt = stmt.order_by(Event.event_date).limit(MAX_RESULTS + 1)
    rows = db.execute(stmt).all()

    criteria = ", ".join(applied) if applied else "no filters"
    if not rows:
        return (
            f"No upcoming events match ({criteria}). "
            "Tell the student nothing matched and offer to widen the search. "
            "Do not invent an event."
        )

    truncated = len(rows) > MAX_RESULTS
    body_lines = []
    for event, company_name in rows[:MAX_RESULTS]:
        when = event.event_date.isoformat()
        if event.event_time:
            when += f" {event.event_time}"
        body_lines.append(
            f"- [event id {event.id}] {event.name} | {company_name} "
            f"| {when} | {event.location} | eligibility: "
            f"{event.eligibility or 'not stated'}"
        )

    header = f"{len(rows[:MAX_RESULTS])} upcoming event(s) matching {criteria}:"
    footer = []
    if truncated:
        footer.append(
            f"(More than {MAX_RESULTS} events match. Only the {MAX_RESULTS} "
            "earliest are shown.)"
        )
    if unknown:
        footer.append(f"(Ignored unknown arguments: {', '.join(unknown)}.)")

    return "\n".join(
        [header, prompts.wrap_untrusted("events table", "\n".join(body_lines))]
        + footer
    )


@safe_tool
def save_job_or_event(
    student_id: int,
    db: Session,
    item_type: str | None = None,
    item_id: Any = None,
    **unknown: Any,
) -> str:
    kind = str(item_type or "").strip().lower().rstrip("s")
    if kind not in {"job", "event"}:
        return (
            f"'{item_type}' is not a valid item_type. Use 'job' or 'event' "
            "and call save_job_or_event again."
        )

    target_id = _as_int(item_id)
    if target_id is None:
        return (
            f"'{item_id}' is not a valid numeric id. Take the id from a "
            "previous search result and call save_job_or_event again."
        )

    if kind == "job":
        item = db.get(models.Job, target_id)
        label = item.title if item else None
        row = SavedJob(student_id=student_id, job_id=target_id)
    else:
        item = db.get(Event, target_id)
        label = item.name if item else None
        row = SavedEvent(student_id=student_id, event_id=target_id)

    if item is None:
        return (
            f"No {kind} with id {target_id} exists, so nothing was saved. "
            f"Search for {kind}s first and use an id from the results."
        )

    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return f"'{label}' ({kind} id {target_id}) was already in the student's saved list."
    return f"Saved '{label}' ({kind} id {target_id}) to the student's list."


TOOL_REGISTRY: dict[str, Callable[..., str]] = {
    "get_student_preferences": get_student_preferences,
    "search_jobs": search_jobs,
    "get_job_details": get_job_details,
    "search_events": search_events,
    "save_job_or_event": save_job_or_event,
}
