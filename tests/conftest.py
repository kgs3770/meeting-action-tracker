"""테스트 픽스처: 격리된 SQLite DB와 인증된 클라이언트."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(autouse=True)
def _reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture
def client():
    return TestClient(app)


def register_and_login(client, email="alice@example.com", password="password123"):
    resp = client.post("/auth/register", json={"email": email, "password": password})
    assert resp.status_code == 201, resp.text
    resp = client.post("/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def auth_headers(client):
    return register_and_login(client)


@pytest.fixture
def other_headers(client):
    return register_and_login(client, email="bob@example.com")


def make_meeting(client, headers, **overrides):
    payload = {
        "title": "주간 스프린트 회의",
        "held_at": "2026-12-14T10:00:00",
        "attendees": ["김광성", "이담당"],
        "notes": "",
    }
    payload.update(overrides)
    resp = client.post("/meetings", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def make_item(client, headers, **overrides):
    payload = {"title": "할 일"}
    payload.update(overrides)
    resp = client.post("/action-items", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()
