from pydantic import BaseModel, ConfigDict, Field, field_validator
from datetime import date, datetime
from decimal import Decimal
from typing import Literal


class StudentSignup(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str
    password: str = Field(min_length=8, max_length=72)
    college_name: str = Field(min_length=2, max_length=200)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()

        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("Enter a valid email address")

        return value


class StudentLogin(BaseModel):
    email: str
    password: str


class StudentResponse(BaseModel):
    id: int
    name: str
    email: str
    college_name: str

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    student: StudentResponse


class CompanySignup(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: str
    password: str = Field(min_length=8, max_length=72)
    location: str = Field(min_length=2, max_length=120)
    description: str | None = None
    contact_information: str | None = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()

        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("Enter a valid email address")

        return value


class CompanyLogin(BaseModel):
    email: str
    password: str


class CompanyResponse(BaseModel):
    id: int
    name: str
    email: str
    location: str
    description: str | None = None
    contact_information: str | None = None

    model_config = ConfigDict(from_attributes=True)


class CompanyTokenResponse(BaseModel):
    access_token: str
    token_type: str
    company: CompanyResponse


class StudentProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    college_name: str | None = Field(default=None, min_length=2, max_length=200)
    city: str | None = Field(default=None, max_length=80)
    state: str | None = Field(default=None, max_length=80)
    country: str | None = Field(default=None, max_length=80)
    career_objective: str | None = None
    degree: str | None = Field(default=None, max_length=120)
    major: str | None = Field(default=None, max_length=120)
    graduation_year: int | None = None
    cgpa: Decimal | None = Field(default=None, ge=0, le=4)
    experience: str | None = None
    phone: str | None = Field(default=None, max_length=40)
    skillset: str | None = None
    profile_picture_url: str | None = Field(default=None, max_length=500)


class StudentProfileResponse(BaseModel):
    id: int
    name: str
    email: str
    college_name: str
    city: str | None = None
    state: str | None = None
    country: str | None = None
    career_objective: str | None = None
    degree: str | None = None
    major: str | None = None
    graduation_year: int | None = None
    cgpa: Decimal | None = None
    experience: str | None = None
    phone: str | None = None
    skillset: str | None = None
    profile_picture_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class CompanyProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    location: str | None = Field(default=None, max_length=120)
    description: str | None = None
    contact_information: str | None = Field(default=None, max_length=500)
    profile_picture_url: str | None = Field(default=None, max_length=500)


class CompanyProfileResponse(BaseModel):
    id: int
    name: str
    email: str
    location: str
    description: str | None = None
    contact_information: str | None = None
    profile_picture_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class JobResponse(BaseModel):
    id: int
    company_id: int
    title: str
    posting_date: date
    deadline: date
    location: str
    salary: Decimal | None = None
    description: str
    category: str
    skills: str | None = None
    is_remote: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApplicationResponse(BaseModel):
    id: int
    student_id: int
    job_id: int
    resume_path: str
    status: str
    applied_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApplicationStatusUpdate(BaseModel):
    status: Literal["Pending", "Reviewed", "Accepted", "Rejected"]


class EventResponse(BaseModel):
    id: int
    company_id: int
    name: str
    description: str
    event_date: date
    event_time: str
    location: str
    eligibility: str | None = None

    model_config = ConfigDict(from_attributes=True)


class EventRegistrationResponse(BaseModel):
    id: int
    student_id: int
    event_id: int
    registered_at: datetime

    model_config = ConfigDict(from_attributes=True)

class StudentBrowseResponse(BaseModel):
    id: int
    name: str
    email: str
    college_name: str
    city: str | None = None
    state: str | None = None
    country: str | None = None
    career_objective: str | None = None
    degree: str | None = None
    major: str | None = None
    graduation_year: int | None = None
    cgpa: Decimal | None = None
    experience: str | None = None
    phone: str | None = None
    skillset: str | None = None
    profile_picture_url: str | None = None

    model_config = ConfigDict(from_attributes=True)

class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    posting_date: date | None = None
    deadline: date
    location: str = Field(min_length=2, max_length=120)
    salary: Decimal | None = Field(default=None, ge=0)
    description: str
    category: str
    skills: str | None = None
    is_remote: bool = False


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    posting_date: date | None = None
    deadline: date | None = None
    location: str | None = Field(default=None, min_length=2, max_length=120)
    salary: Decimal | None = Field(default=None, ge=0)
    description: str | None = None
    category: str | None = None
    skills: str | None = None
    is_remote: bool | None = None

class EventCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str
    event_date: date
    event_time: str = Field(min_length=2, max_length=20)
    location: str = Field(min_length=2, max_length=120)
    eligibility: str | None = None


class EventUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    event_date: date | None = None
    event_time: str | None = Field(default=None, min_length=2, max_length=20)
    location: str | None = Field(default=None, min_length=2, max_length=120)
    eligibility: str | None = None