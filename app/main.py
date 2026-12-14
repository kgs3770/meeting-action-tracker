"""FastAPI 애플리케이션 진입점.

운영 관점의 기본기를 포함합니다.
- GET /health 헬스체크
- 요청마다 method/path/status/소요시간을 JSON 한 줄로 남기는 구조화 로그
- 모든 오류를 {"error": {"code": ..., "message": ...}} 형태로 통일
"""

import json
import logging
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .database import Base, engine
from .routers import action_items, auth, meetings, reminders, stats

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("meeting_action_tracker")

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="회의 액션아이템 추적기",
    description=(
        "회의록에서 액션아이템을 규칙 기반으로 추출하고, 담당자·마감일·"
        "상태를 추적해 마감 리마인더와 통계를 제공하는 백엔드 API입니다."
    ),
    version="1.0.0",
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(
        json.dumps(
            {
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": duration_ms,
            },
            ensure_ascii=False,
        )
    )
    return response


def _error_response(status_code: int, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": status_code, "message": message}},
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return _error_response(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return _error_response(422, "요청 형식이 올바르지 않습니다.")


app.include_router(auth.router)
app.include_router(meetings.router)
app.include_router(action_items.router)
app.include_router(reminders.router)
app.include_router(stats.router)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
