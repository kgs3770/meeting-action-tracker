"""액션아이템 통계 라우트."""

from collections import Counter
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models, schemas
from ..auth import get_current_user
from ..database import get_db

router = APIRouter(prefix="/stats", tags=["stats"])

STATUSES = ("todo", "in_progress", "done")


@router.get("/summary", response_model=schemas.StatsResponse)
def summary(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    items = (
        db.query(models.ActionItem)
        .filter(models.ActionItem.user_id == current_user.id)
        .all()
    )
    today = date.today()
    total = len(items)
    done = sum(1 for item in items if item.status == "done")
    overdue_count = sum(
        1
        for item in items
        if item.due_date is not None and item.due_date < today and item.status != "done"
    )
    by_status = {status: 0 for status in STATUSES}
    by_status.update(Counter(item.status for item in items))
    by_assignee = dict(
        Counter(item.assignee_name or "미지정" for item in items)
    )
    return schemas.StatsResponse(
        total=total,
        done=done,
        completion_rate=round(done / total * 100, 1) if total else 0.0,
        overdue_count=overdue_count,
        by_status=by_status,
        by_assignee=by_assignee,
    )
