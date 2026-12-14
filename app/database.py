"""SQLAlchemy 엔진, 세션 팩토리, 선언적 베이스."""

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import DATABASE_URL

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """요청 단위 DB 세션을 제공하고 종료 시 닫습니다."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
