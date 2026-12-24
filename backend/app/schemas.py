from datetime import time
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class SiteInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    state: str = Field(default="", max_length=100)
    zip: str = Field(default="", max_length=20)
    city: str = Field(default="", max_length=100)
    address: str = Field(default="", max_length=400)
    time_zone: str = "America/Los_Angeles"

    @field_validator("name")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Name cannot be blank")
        return value.strip()

    @field_validator("time_zone")
    @classmethod
    def valid_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Unknown IANA time zone") from exc
        return value


class StaffInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    role: Literal["admin", "manager"]
    is_active: bool = True
    _name = field_validator("name")(SiteInput.nonblank.__func__)


class VisitorInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    _name = field_validator("name")(SiteInput.nonblank.__func__)

    @field_validator("email", mode="before")
    @classmethod
    def optional_email(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value


class EmailInput(BaseModel):
    email: EmailStr


class VerifyInput(EmailInput):
    code: str = Field(pattern=r"^\d{6}$")


class ManagersInput(BaseModel):
    manager_ids: list[int]


class ScheduleInput(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_at: time
    end_at: time

    @model_validator(mode="after")
    def valid_interval(self):
        if self.end_at <= self.start_at:
            raise ValueError("End must be after start; split overnight hours across days")
        return self


class SchedulesInput(BaseModel):
    schedules: list[ScheduleInput]

    @model_validator(mode="after")
    def unique_days(self):
        days = [s.day_of_week for s in self.schedules]
        if len(days) != len(set(days)):
            raise ValueError("Only one schedule per weekday")
        return self


class CheckinInput(BaseModel):
    visitor_id: int = Field(gt=0)


class StaffOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: str
    is_active: bool
