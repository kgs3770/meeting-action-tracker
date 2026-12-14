"""회의 CRUD와 회의록 액션아이템 추출 라우트.

모든 조회는 user_id로 스코핑합니다. 다른 사용자의 회의는 존재 자체를
드러내지 않기 위해 403이 아닌 404를 반환합니다.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from .. import models, schemas
from ..auth import get_current_user
from ..database import get_db
from ..parser import parse_notes

router = APIRouter(prefix="/meetings", tags=["meetings"])


def _get_own_meeting(
    db: Session, user: models.User, meeting_id: int
) -> models.Meeting:
    meeting = (
        db.query(models.Meeting)
        .filter(models.Meeting.id == meeting_id, models.Meeting.user_id == user.id)
        .first()
    )
    if meeting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="회의를 찾을 수 없습니다."
        )
    return meeting


@router.post(
    "", response_model=schemas.MeetingOut, status_code=status.HTTP_201_CREATED
)
def create_meeting(
    payload: schemas.MeetingCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    meeting = models.Meeting(
        user_id=current_user.id,
        title=payload.title,
        held_at=payload.held_at,
        notes=payload.notes,
    )
    meeting.attendees = payload.attendees
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return meeting


@router.get("", response_model=list[schemas.MeetingOut])
def list_meetings(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return (
        db.query(models.Meeting)
        .filter(models.Meeting.user_id == current_user.id)
        .order_by(models.Meeting.held_at.desc(), models.Meeting.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{meeting_id}", response_model=schemas.MeetingOut)
def get_meeting(
    meeting_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return _get_own_meeting(db, current_user, meeting_id)


@router.patch("/{meeting_id}", response_model=schemas.MeetingOut)
def update_meeting(
    meeting_id: int,
    payload: schemas.MeetingUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    meeting = _get_own_meeting(db, current_user, meeting_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(meeting, field, value)
    db.commit()
    db.refresh(meeting)
    return meeting


@router.delete("/{meeting_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meeting(
    meeting_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    meeting = _get_own_meeting(db, current_user, meeting_id)
    # 연결된 액션아이템은 지우지 않고 회의 연결만 해제합니다.
    db.query(models.ActionItem).filter(
        models.ActionItem.meeting_id == meeting.id,
        models.ActionItem.user_id == current_user.id,
    ).update({models.ActionItem.meeting_id: None})
    db.delete(meeting)
    db.commit()
    return None


@router.post("/{meeting_id}/extract", response_model=schemas.ExtractResponse)
def extract_action_items(
    meeting_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """회의록에서 액션아이템을 추출합니다. 재실행해도 중복 생성되지 않습니다.

    멱등성 기준: 같은 회의 안에서 (제목, 담당자, 마감일)이 모두 같은
    기존 항목이 있으면 건너뛰고 skipped_count에 셉니다.
    """
    meeting = _get_own_meeting(db, current_user, meeting_id)
    parsed_items = parse_notes(meeting.notes, meeting.held_at.year)

    existing_keys = {
        (item.title, item.assignee_name, item.due_date)
        for item in db.query(models.ActionItem)
        .filter(
            models.ActionItem.meeting_id == meeting.id,
            models.ActionItem.user_id == current_user.id,
        )
        .all()
    }

    created: list[models.ActionItem] = []
    skipped = 0
    for parsed in parsed_items:
        key = (parsed.title, parsed.assignee_name, parsed.due_date)
        if key in existing_keys:
            skipped += 1
            continue
        existing_keys.add(key)
        item = models.ActionItem(
            user_id=current_user.id,
            meeting_id=meeting.id,
            title=parsed.title,
            assignee_name=parsed.assignee_name,
            due_date=parsed.due_date,
            status="todo",
            priority=parsed.priority,
        )
        db.add(item)
        db.flush()
        db.add(
            models.ActionItemHistory(
                action_item_id=item.id,
                user_id=current_user.id,
                event="created",
                old_value=None,
                new_value=item.status,
            )
        )
        created.append(item)

    db.commit()
    for item in created:
        db.refresh(item)
    return schemas.ExtractResponse(
        created=[schemas.ActionItemOut.model_validate(item) for item in created],
        created_count=len(created),
        skipped_count=skipped,
    )
