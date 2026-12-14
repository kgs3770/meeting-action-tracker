"""액션아이템 CRUD와 변경 이력 라우트."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from .. import models, schemas
from ..auth import get_current_user
from ..database import get_db

router = APIRouter(prefix="/action-items", tags=["action-items"])


def _get_own_item(
    db: Session, user: models.User, item_id: int
) -> models.ActionItem:
    item = (
        db.query(models.ActionItem)
        .filter(models.ActionItem.id == item_id, models.ActionItem.user_id == user.id)
        .first()
    )
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="액션아이템을 찾을 수 없습니다.",
        )
    return item


def _record_history(
    db: Session,
    user: models.User,
    item: models.ActionItem,
    event: str,
    old_value: str | None,
    new_value: str | None,
) -> None:
    db.add(
        models.ActionItemHistory(
            action_item_id=item.id,
            user_id=user.id,
            event=event,
            old_value=old_value,
            new_value=new_value,
        )
    )


@router.post(
    "", response_model=schemas.ActionItemOut, status_code=status.HTTP_201_CREATED
)
def create_action_item(
    payload: schemas.ActionItemCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if payload.meeting_id is not None:
        meeting = (
            db.query(models.Meeting)
            .filter(
                models.Meeting.id == payload.meeting_id,
                models.Meeting.user_id == current_user.id,
            )
            .first()
        )
        if meeting is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="회의를 찾을 수 없습니다.",
            )
    item = models.ActionItem(user_id=current_user.id, **payload.model_dump())
    db.add(item)
    db.flush()
    _record_history(db, current_user, item, "created", None, item.status)
    db.commit()
    db.refresh(item)
    return item


@router.get("", response_model=list[schemas.ActionItemOut])
def list_action_items(
    status_filter: schemas.Status | None = Query(default=None, alias="status"),
    assignee: str | None = Query(default=None),
    overdue: bool | None = Query(default=None),
    meeting_id: int | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    query = db.query(models.ActionItem).filter(
        models.ActionItem.user_id == current_user.id
    )
    if status_filter is not None:
        query = query.filter(models.ActionItem.status == status_filter)
    if assignee is not None:
        query = query.filter(models.ActionItem.assignee_name == assignee)
    if meeting_id is not None:
        query = query.filter(models.ActionItem.meeting_id == meeting_id)
    if overdue is not None:
        today = date.today()
        if overdue:
            query = query.filter(
                models.ActionItem.due_date.is_not(None),
                models.ActionItem.due_date < today,
                models.ActionItem.status != "done",
            )
        else:
            query = query.filter(
                (models.ActionItem.due_date.is_(None))
                | (models.ActionItem.due_date >= today)
                | (models.ActionItem.status == "done")
            )
    return (
        query.order_by(
            models.ActionItem.due_date.is_(None),
            models.ActionItem.due_date.asc(),
            models.ActionItem.id.asc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{item_id}", response_model=schemas.ActionItemOut)
def get_action_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return _get_own_item(db, current_user, item_id)


@router.patch("/{item_id}", response_model=schemas.ActionItemOut)
def update_action_item(
    item_id: int,
    payload: schemas.ActionItemUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    item = _get_own_item(db, current_user, item_id)
    updates = payload.model_dump(exclude_unset=True)
    old_status = item.status
    for field, value in updates.items():
        setattr(item, field, value)
    if "status" in updates and updates["status"] != old_status:
        _record_history(
            db, current_user, item, "status_changed", old_status, updates["status"]
        )
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_action_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    item = _get_own_item(db, current_user, item_id)
    db.query(models.ActionItemHistory).filter(
        models.ActionItemHistory.action_item_id == item.id
    ).delete()
    db.delete(item)
    db.commit()
    return None


@router.get("/{item_id}/history", response_model=list[schemas.HistoryOut])
def get_action_item_history(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    item = _get_own_item(db, current_user, item_id)
    return (
        db.query(models.ActionItemHistory)
        .filter(
            models.ActionItemHistory.action_item_id == item.id,
            models.ActionItemHistory.user_id == current_user.id,
        )
        .order_by(models.ActionItemHistory.id.asc())
        .all()
    )
