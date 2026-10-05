from pydantic import BaseModel, ConfigDict, Field, field_validator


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