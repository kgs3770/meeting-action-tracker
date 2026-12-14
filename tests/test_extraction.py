"""회의록 추출 패턴과 멱등성 테스트."""

from app.parser import parse_notes
from tests.conftest import make_meeting


def test_extract_checkbox_pattern(client, auth_headers):
    meeting = make_meeting(
        client,
        auth_headers,
        notes="- [ ] @김광성 API 문서 작성 (마감: 2026-12-20) (우선순위: 높음)",
    )
    resp = client.post(f"/meetings/{meeting['id']}/extract", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["created_count"] == 1
    assert body["skipped_count"] == 0
    item = body["created"][0]
    assert item["title"] == "API 문서 작성"
    assert item["assignee_name"] == "김광성"
    assert item["due_date"] == "2026-12-20"
    assert item["priority"] == "high"
    assert item["status"] == "todo"
    assert item["meeting_id"] == meeting["id"]


def test_extract_labeled_pattern(client, auth_headers):
    meeting = make_meeting(
        client,
        auth_headers,
        notes="담당: 김광성 / 할 일: 배포 체크리스트 작성 / 마감: 2026-12-21",
    )
    body = client.post(f"/meetings/{meeting['id']}/extract", headers=auth_headers).json()
    assert body["created_count"] == 1
    item = body["created"][0]
    assert item["title"] == "배포 체크리스트 작성"
    assert item["assignee_name"] == "김광성"
    assert item["due_date"] == "2026-12-21"


def test_extract_korean_sentence_pattern_uses_meeting_year(client, auth_headers):
    meeting = make_meeting(
        client,
        auth_headers,
        held_at="2026-12-14T10:00:00",
        notes="김광성님이 12월 20일까지 테스트 코드를 작성하기로 했다",
    )
    body = client.post(f"/meetings/{meeting['id']}/extract", headers=auth_headers).json()
    assert body["created_count"] == 1
    item = body["created"][0]
    assert item["title"] == "테스트 코드 작성"
    assert item["assignee_name"] == "김광성"
    assert item["due_date"] == "2026-12-20"


def test_extract_mixed_notes_ignores_unmatched_lines(client, auth_headers):
    notes = "\n".join(
        [
            "오늘 회의에서는 배포 일정을 논의했다.",
            "- [ ] @김광성 API 문서 작성 (마감: 2026-12-20)",
            "담당: 이담당 / 할 일: QA 시나리오 정리 / 마감: 2026-12-22",
            "다음 회의는 다음 주 월요일이다.",
        ]
    )
    meeting = make_meeting(client, auth_headers, notes=notes)
    body = client.post(f"/meetings/{meeting['id']}/extract", headers=auth_headers).json()
    assert body["created_count"] == 2
    titles = {item["title"] for item in body["created"]}
    assert titles == {"API 문서 작성", "QA 시나리오 정리"}


def test_extract_is_idempotent(client, auth_headers):
    meeting = make_meeting(
        client,
        auth_headers,
        notes="- [ ] @김광성 API 문서 작성 (마감: 2026-12-20)\n"
        "김광성님이 12월 20일까지 테스트 코드를 작성하기로 했다",
    )
    first = client.post(f"/meetings/{meeting['id']}/extract", headers=auth_headers).json()
    assert first["created_count"] == 2
    assert first["skipped_count"] == 0

    second = client.post(f"/meetings/{meeting['id']}/extract", headers=auth_headers).json()
    assert second["created_count"] == 0
    assert second["skipped_count"] == 2

    items = client.get("/action-items", headers=auth_headers).json()
    assert len(items) == 2


def test_extract_after_notes_edit_only_adds_new(client, auth_headers):
    meeting = make_meeting(
        client, auth_headers, notes="- [ ] @김광성 API 문서 작성 (마감: 2026-12-20)"
    )
    client.post(f"/meetings/{meeting['id']}/extract", headers=auth_headers)
    client.patch(
        f"/meetings/{meeting['id']}",
        json={
            "notes": "- [ ] @김광성 API 문서 작성 (마감: 2026-12-20)\n"
            "- [ ] @이담당 릴리스 노트 작성 (마감: 2026-12-23)"
        },
        headers=auth_headers,
    )
    body = client.post(f"/meetings/{meeting['id']}/extract", headers=auth_headers).json()
    assert body["created_count"] == 1
    assert body["skipped_count"] == 1
    assert body["created"][0]["title"] == "릴리스 노트 작성"


def test_parser_sentence_without_object_particle():
    items = parse_notes("김광성님이 1월 5일까지 배포 점검하기로 했다", 2027)
    assert len(items) == 1
    assert items[0].title == "배포 점검"
    assert items[0].due_date.isoformat() == "2027-01-05"
