"""인증과 사용자 스코핑 테스트."""

from tests.conftest import make_item, make_meeting


def test_register_and_login(client):
    resp = client.post(
        "/auth/register",
        json={"email": "alice@example.com", "password": "password123"},
    )
    assert resp.status_code == 201
    assert resp.json()["email"] == "alice@example.com"
    assert "hashed_password" not in resp.json()

    resp = client.post(
        "/auth/login",
        data={"username": "alice@example.com", "password": "password123"},
    )
    assert resp.status_code == 200
    assert resp.json()["token_type"] == "bearer"
    assert resp.json()["access_token"]


def test_register_duplicate_email_conflict(client, auth_headers):
    resp = client.post(
        "/auth/register",
        json={"email": "alice@example.com", "password": "password123"},
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == 409


def test_login_wrong_password(client, auth_headers):
    resp = client.post(
        "/auth/login",
        data={"username": "alice@example.com", "password": "wrong-password"},
    )
    assert resp.status_code == 401


def test_protected_route_requires_token(client):
    assert client.get("/meetings").status_code == 401
    assert client.get("/action-items").status_code == 401
    assert client.get("/stats/summary").status_code == 401


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_cross_user_meeting_returns_404(client, auth_headers, other_headers):
    meeting = make_meeting(client, auth_headers)
    assert client.get(f"/meetings/{meeting['id']}", headers=other_headers).status_code == 404
    assert (
        client.patch(
            f"/meetings/{meeting['id']}", json={"title": "탈취"}, headers=other_headers
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/meetings/{meeting['id']}", headers=other_headers).status_code
        == 404
    )
    assert (
        client.post(f"/meetings/{meeting['id']}/extract", headers=other_headers).status_code
        == 404
    )
    # 목록에도 보이지 않는다.
    assert client.get("/meetings", headers=other_headers).json() == []


def test_cross_user_action_item_returns_404(client, auth_headers, other_headers):
    item = make_item(client, auth_headers, title="비밀 할 일")
    assert client.get(f"/action-items/{item['id']}", headers=other_headers).status_code == 404
    assert (
        client.patch(
            f"/action-items/{item['id']}", json={"status": "done"}, headers=other_headers
        ).status_code
        == 404
    )
    assert (
        client.get(f"/action-items/{item['id']}/history", headers=other_headers).status_code
        == 404
    )
    assert client.get("/action-items", headers=other_headers).json() == []
