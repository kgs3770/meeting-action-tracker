"""환경 변수에서 읽는 애플리케이션 설정.

개발 편의를 위한 기본값이 들어 있지만, 운영 환경에서는 SECRET_KEY를
반드시 실제 비밀값으로 교체해야 합니다.
"""

import os

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./meeting_action_tracker.db")
