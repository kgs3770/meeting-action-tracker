"""회의 CRUD 테스트."""

from tests.conftest import make_meeting


def test_meeting_crud(client, auth_headers):
    meeting = make_meeting(client, auth_headers, notes="회의록 원문")
    assert meeting["title"] == "주간 스프린트 회의"
    assert meeting["attendees"] == ["김광성", "이담당"]
    assert meeting["notes"] == "회의록 원문"

    resp = client.get(f"/meetings/{meeting['id']}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["id"] == meeting["id"]

    resp = client.patch(
        f"/meetings/{meeting['id']}",
        json={"title": "수정된 회의", "attendees": ["김광성"]},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["title"] == "수정된 회의"
    assert resp.json()["attendees"] == ["김광성"]

    resp = client.delete(f"/meetings/{meeting['id']}", headers=auth_headers)
    assert resp.status_code == 204
    assert client.get(f"/meetings/{meeting['id']}", headers=auth_headers).status_code == 404


def test_meeting_list_pagination(client, auth_headers):
    for i in range(5):
        make_meeting(client, auth_headers, title=f"회의 {i}")
    page = client.get("/meetings?skip=0&limit=2", headers=auth_headers).json()
    assert len(page) == 2
    page = client.get("/meetings?skip=4&limit=2", headers=auth_headers).json()
    assert len(page) == 1
    # limit 상한 100을 넘기면 검증 오류
    assert client.get("/meetings?limit=101", headers=auth_headers).status_code == 422


def test_delete_meeting_unlinks_action_items(client, auth_headers):
    meeting = make_meeting(
        client, auth_headers, notes="- [ ] @김광성 API 문서 작성 (마감: 2026-12-20)"
    )
    extracted = client.post(
        f"/meetings/{meeting['id']}/extract", headers=auth_headers
    ).json()
    item_id = extracted["created"][0]["id"]

    assert client.delete(f"/meetings/{meeting['id']}", headers=auth_headers).status_code == 204
    item = client.get(f"/action-items/{item_id}", headers=auth_headers).json()
    assert item["meeting_id"] is None
