"""액션아이템 CRUD, 필터, 이력 테스트."""

from datetime import date, timedelta

from tests.conftest import make_item, make_meeting


def test_action_item_crud(client, auth_headers):
    item = make_item(
        client,
        auth_headers,
        title="API 문서 작성",
        assignee_name="김광성",
        due_date="2026-12-20",
        priority="high",
    )
    assert item["status"] == "todo"
    assert item["priority"] == "high"

    resp = client.patch(
        f"/action-items/{item['id']}", json={"status": "in_progress"}, headers=auth_headers
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "in_progress"

    assert client.delete(f"/action-items/{item['id']}", headers=auth_headers).status_code == 204
    assert client.get(f"/action-items/{item['id']}", headers=auth_headers).status_code == 404


def test_create_item_with_unknown_meeting_returns_404(client, auth_headers):
    resp = client.post(
        "/action-items",
        json={"title": "할 일", "meeting_id": 9999},
        headers=auth_headers,
    )
    assert resp.status_code == 404


def test_create_item_linked_to_meeting(client, auth_headers):
    meeting = make_meeting(client, auth_headers)
    item = make_item(client, auth_headers, meeting_id=meeting["id"])
    assert item["meeting_id"] == meeting["id"]
    filtered = client.get(
        f"/action-items?meeting_id={meeting['id']}", headers=auth_headers
    ).json()
    assert [i["id"] for i in filtered] == [item["id"]]


def test_filters_status_and_assignee(client, auth_headers):
    make_item(client, auth_headers, title="A", assignee_name="김광성", status="todo")
    make_item(client, auth_headers, title="B", assignee_name="김광성", status="done")
    make_item(client, auth_headers, title="C", assignee_name="이담당", status="todo")

    by_status = client.get("/action-items?status=todo", headers=auth_headers).json()
    assert {i["title"] for i in by_status} == {"A", "C"}
    by_assignee = client.get(
        "/action-items", params={"assignee": "김광성"}, headers=auth_headers
    ).json()
    assert {i["title"] for i in by_assignee} == {"A", "B"}
    combined = client.get(
        "/action-items",
        params={"assignee": "김광성", "status": "done"},
        headers=auth_headers,
    ).json()
    assert [i["title"] for i in combined] == ["B"]


def test_overdue_filter(client, auth_headers):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    make_item(client, auth_headers, title="기한 초과", due_date=yesterday)
    make_item(client, auth_headers, title="기한 초과지만 완료", due_date=yesterday, status="done")
    make_item(client, auth_headers, title="내일 마감", due_date=tomorrow)
    make_item(client, auth_headers, title="마감 없음")

    overdue = client.get("/action-items?overdue=true", headers=auth_headers).json()
    assert [i["title"] for i in overdue] == ["기한 초과"]
    not_overdue = client.get("/action-items?overdue=false", headers=auth_headers).json()
    assert {i["title"] for i in not_overdue} == {
        "기한 초과지만 완료",
        "내일 마감",
        "마감 없음",
    }


def test_history_records_creation_and_status_changes(client, auth_headers):
    item = make_item(client, auth_headers, title="이력 테스트")
    client.patch(
        f"/action-items/{item['id']}", json={"status": "in_progress"}, headers=auth_headers
    )
    # 상태가 그대로인 수정은 이력을 남기지 않는다.
    client.patch(
        f"/action-items/{item['id']}", json={"title": "이력 테스트 2"}, headers=auth_headers
    )
    client.patch(
        f"/action-items/{item['id']}", json={"status": "done"}, headers=auth_headers
    )

    history = client.get(f"/action-items/{item['id']}/history", headers=auth_headers).json()
    assert [(h["event"], h["old_value"], h["new_value"]) for h in history] == [
        ("created", None, "todo"),
        ("status_changed", "todo", "in_progress"),
        ("status_changed", "in_progress", "done"),
    ]
