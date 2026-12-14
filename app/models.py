"""SQLAlchemy 모델: 사용자, 회의, 액션아이템, 변경 이력."""

import json
from datetime import UTC, datetime

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from .database import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    meetings = relationship("Meeting", back_populates="owner")
    action_items = relationship("ActionItem", back_populates="owner")


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    title = Column(String, nullable=False)
    held_at = Column(DateTime, nullable=False)
    # 참석자 목록은 JSON 문자열로 저장하고 attendees 프로퍼티로 노출합니다.
    attendees_json = Column(Text, default="[]", nullable=False)
    notes = Column(Text, default="", nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    owner = relationship("User", back_populates="meetings")
    action_items = relationship("ActionItem", back_populates="meeting")

    @property
    def attendees(self) -> list[str]:
        try:
            value = json.loads(self.attendees_json or "[]")
        except json.JSONDecodeError:
            return []
        return value if isinstance(value, list) else []

    @attendees.setter
    def attendees(self, value: list[str]) -> None:
        self.attendees_json = json.dumps(value or [], ensure_ascii=False)


class ActionItem(Base):
    __tablename__ = "action_items"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    meeting_id = Column(Integer, ForeignKey("meetings.id"), index=True, nullable=True)
    title = Column(String, nullable=False)
    assignee_name = Column(String, index=True, nullable=True)
    due_date = Column(Date, index=True, nullable=True)
    status = Column(String, default="todo", index=True, nullable=False)
    priority = Column(String, default="medium", nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    owner = relationship("User", back_populates="action_items")
    meeting = relationship("Meeting", back_populates="action_items")
    history = relationship(
        "ActionItemHistory", back_populates="action_item", order_by="ActionItemHistory.id"
    )


class ActionItemHistory(Base):
    """액션아이템 생성·상태 변경 감사 이력."""

    __tablename__ = "action_item_history"

    id = Column(Integer, primary_key=True, index=True)
    action_item_id = Column(
        Integer, ForeignKey("action_items.id"), index=True, nullable=False
    )
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    event = Column(String, nullable=False)  # created | status_changed
    old_value = Column(String, nullable=True)
    new_value = Column(String, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    action_item = relationship("ActionItem", back_populates="history")
