"""Pydantic v2 요청/응답 스키마."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Status = Literal["todo", "in_progress", "done"]
Priority = Literal["low", "medium", "high"]


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    email: str | None = None


class MeetingCreate(BaseModel):
    title: str = Field(min_length=1)
    held_at: datetime
    attendees: list[str] = Field(default_factory=list)
    notes: str = ""


class MeetingUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    held_at: datetime | None = None
    attendees: list[str] | None = None
    notes: str | None = None


class MeetingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    held_at: datetime
    attendees: list[str]
    notes: str
    created_at: datetime
    updated_at: datetime


class ActionItemCreate(BaseModel):
    title: str = Field(min_length=1)
    assignee_name: str | None = None
    due_date: date | None = None
    status: Status = "todo"
    priority: Priority = "medium"
    meeting_id: int | None = None


class ActionItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    assignee_name: str | None = None
    due_date: date | None = None
    status: Status | None = None
    priority: Priority | None = None


class ActionItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    meeting_id: int | None
    title: str
    assignee_name: str | None
    due_date: date | None
    status: Status
    priority: Priority
    created_at: datetime
    updated_at: datetime


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action_item_id: int
    event: str
    old_value: str | None
    new_value: str | None
    created_at: datetime


class ExtractResponse(BaseModel):
    created: list[ActionItemOut]
    created_count: int
    skipped_count: int


class RemindersResponse(BaseModel):
    within_days: int
    overdue: list[ActionItemOut]
    due_soon: list[ActionItemOut]


class StatsResponse(BaseModel):
    total: int
    done: int
    completion_rate: float
    overdue_count: int
    by_status: dict[str, int]
    by_assignee: dict[str, int]
