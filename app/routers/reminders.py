"""마감 임박·기한 초과 액션아이템 리마인더 라우트."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import models, schemas
from ..auth import get_current_user
from ..database import get_db

router = APIRouter(prefix="/reminders", tags=["reminders"])


@router.get("/due", response_model=schemas.RemindersResponse)
def due_reminders(
    within_days: int = Query(default=7, ge=0, le=365),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """완료되지 않은 항목 중 기한 초과분과 N일 이내 마감분을 나눠 반환합니다."""
    today = date.today()
    horizon = today + timedelta(days=within_days)
    items = (
        db.query(models.ActionItem)
        .filter(
            models.ActionItem.user_id == current_user.id,
            models.ActionItem.status != "done",
            models.ActionItem.due_date.is_not(None),
            models.ActionItem.due_date <= horizon,
        )
        .order_by(models.ActionItem.due_date.asc(), models.ActionItem.id.asc())
        .all()
    )
    overdue = [item for item in items if item.due_date < today]
    due_soon = [item for item in items if item.due_date >= today]
    return schemas.RemindersResponse(
        within_days=within_days,
        overdue=[schemas.ActionItemOut.model_validate(item) for item in overdue],
        due_soon=[schemas.ActionItemOut.model_validate(item) for item in due_soon],
    )
