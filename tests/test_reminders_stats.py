"""리마인더와 통계 테스트."""

from datetime import date, timedelta

from tests.conftest import make_item


def _iso(days_from_today: int) -> str:
    return (date.today() + timedelta(days=days_from_today)).isoformat()


def test_reminders_groups_overdue_and_due_soon(client, auth_headers):
    make_item(client, auth_headers, title="3일 초과", due_date=_iso(-3))
    make_item(client, auth_headers, title="1일 초과", due_date=_iso(-1))
    make_item(client, auth_headers, title="오늘 마감", due_date=_iso(0))
    make_item(client, auth_headers, title="5일 뒤 마감", due_date=_iso(5))
    make_item(client, auth_headers, title="30일 뒤 마감", due_date=_iso(30))
    make_item(client, auth_headers, title="완료된 초과", due_date=_iso(-2), status="done")
    make_item(client, auth_headers, title="마감 없음")

    body = client.get("/reminders/due?within_days=7", headers=auth_headers).json()
    assert body["within_days"] == 7
    # 마감일 순 정렬, 완료 항목 제외
    assert [i["title"] for i in body["overdue"]] == ["3일 초과", "1일 초과"]
    assert [i["title"] for i in body["due_soon"]] == ["오늘 마감", "5일 뒤 마감"]


def test_reminders_within_days_zero(client, auth_headers):
    make_item(client, auth_headers, title="오늘 마감", due_date=_iso(0))
    make_item(client, auth_headers, title="내일 마감", due_date=_iso(1))
    body = client.get("/reminders/due?within_days=0", headers=auth_headers).json()
    assert [i["title"] for i in body["due_soon"]] == ["오늘 마감"]


def test_stats_summary(client, auth_headers):
    make_item(client, auth_headers, title="A", assignee_name="김광성", status="done")
    make_item(
        client,
        auth_headers,
        title="B",
        assignee_name="김광성",
        status="in_progress",
        due_date=_iso(-1),
    )
    make_item(client, auth_headers, title="C", assignee_name="이담당", status="todo")
    make_item(client, auth_headers, title="D", status="todo")

    body = client.get("/stats/summary", headers=auth_headers).json()
    assert body["total"] == 4
    assert body["done"] == 1
    assert body["completion_rate"] == 25.0
    assert body["overdue_count"] == 1
    assert body["by_status"] == {"todo": 2, "in_progress": 1, "done": 1}
    assert body["by_assignee"] == {"김광성": 2, "이담당": 1, "미지정": 1}


def test_stats_empty(client, auth_headers):
    body = client.get("/stats/summary", headers=auth_headers).json()
    assert body["total"] == 0
    assert body["completion_rate"] == 0.0
    assert body["by_status"] == {"todo": 0, "in_progress": 0, "done": 0}
    assert body["by_assignee"] == {}
