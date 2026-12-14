import re
import unicodedata
import uuid
from datetime import datetime, timezone
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    PlainSerializer,
    field_validator,
    model_validator,
)


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


UtcDatetime = Annotated[
    datetime,
    AfterValidator(_utc),
    PlainSerializer(lambda d: _utc(d).isoformat().replace("+00:00", "Z"), return_type=str),
]

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
_COMMON = {
    "password1234", "123456789012", "qwertyuiop12", "iloveyou1234", "welcome12345",
    "letmein12345", "administrator1", "password12345", "changeme1234", "abc123abc123",
}


def password_problems(password: str, username: str = "", email: str = "") -> list[str]:
    problems: list[str] = []
    if len(password) < 12:
        problems.append("use at least 12 characters")
    if len(password) > 128:
        problems.append("use at most 128 characters")
    if not re.search(r"[A-Za-z]", password):
        problems.append("include at least one letter")
    if not re.search(r"\d", password):
        problems.append("include at least one number")
    if len(set(password)) < 5:
        problems.append("use more different characters")
    if password.lower() in _COMMON:
        problems.append("avoid very common passwords")
    if len(username) >= 3 and username.lower() in password.lower():
        problems.append("do not include your username")
    local = email.split("@")[0].lower()
    if len(local) >= 4 and local in password.lower():
        problems.append("do not include your email name")
    return problems


def _clean_name(v: str) -> str:
    v = unicodedata.normalize("NFC", v).strip()
    if any(unicodedata.category(c).startswith("C") for c in v):
        raise ValueError("must not contain control characters")
    if not (2 <= len(v) <= 60):
        raise ValueError("must be 2 to 60 characters")
    return v


class SignupIn(BaseModel):
    display_name: str
    email: EmailStr
    username: str
    password: str = Field(max_length=256)
    confirm_password: str = Field(max_length=256)

    @field_validator("display_name")
    @classmethod
    def _dn(cls, v: str) -> str:
        return _clean_name(v)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if len(v) > 254:
            raise ValueError("is too long")
        return v

    @field_validator("username")
    @classmethod
    def _user(cls, v: str) -> str:
        v = v.strip()
        if not USERNAME_RE.match(v):
            raise ValueError("must be 3 to 30 letters, numbers or underscores")
        return v.lower()

    @model_validator(mode="after")
    def _pw(self) -> "SignupIn":
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        problems = password_problems(self.password, self.username, self.email)
        if problems:
            raise ValueError("Password: " + "; ".join(problems))
        return self


class LoginIn(BaseModel):
    identifier: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("identifier")
    @classmethod
    def _ident(cls, v: str) -> str:
        return v.strip().lower()


class ProfileIn(BaseModel):
    display_name: str

    @field_validator("display_name")
    @classmethod
    def _dn(cls, v: str) -> str:
        return _clean_name(v)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    display_name: str
    email: str
    username: str
    created_at: UtcDatetime


class SessionOut(BaseModel):
    id: uuid.UUID
    created_at: UtcDatetime
    last_seen_at: UtcDatetime
    expires_at: UtcDatetime
    ip: str
    user_agent: str
    current: bool


class LoginOut(BaseModel):
    user: UserOut
    login_at: UtcDatetime
    expires_at: UtcDatetime


class MeOut(BaseModel):
    user: UserOut
    login_at: UtcDatetime
    sessions: list[SessionOut]


class FileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    original_name: str
    content_type: str
    size_bytes: int
    created_at: UtcDatetime
