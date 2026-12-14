# 회의 액션아이템 추적기 (Meeting Action Item Tracker)

회의록에 적힌 "누가, 무엇을, 언제까지"를 액션아이템으로 추출해 담당자·마감일·상태를 추적하고, 마감 리마인더와 완료 통계를 제공하는 백엔드 API입니다.

## 문제 정의

회의에서 정한 할 일은 회의록 안에 묻히기 쉽습니다. 담당자와 마감일이 문장 속에 흩어져 있으면 회의가 끝난 뒤 아무도 다시 열어보지 않고, 결국 다음 회의에서 "그거 어떻게 됐어요?"를 반복하게 됩니다.

이 프로젝트는 그 빈틈을 메웁니다. 회의록 원문을 저장해 두고, 정해진 형식으로 적힌 액션아이템을 규칙 기반으로 추출해 추적 가능한 항목으로 바꿉니다. 추출을 다시 실행해도 중복이 생기지 않고, 기한이 지난 항목과 마감이 임박한 항목을 한 번에 확인할 수 있습니다.

## 주요 기능

- **인증**: 회원가입/로그인, JWT(HS256) 발급, OAuth2 password flow. 모든 데이터는 `user_id`로 스코핑되며 다른 사용자의 데이터는 존재를 드러내지 않기 위해 404를 반환합니다.
- **회의 CRUD**: 제목, 개최 일시, 참석자 목록, 회의록 원문 저장. 목록은 페이지네이션(`skip`/`limit`, 최대 100)을 지원합니다.
- **액션아이템 추출**: `POST /meetings/{id}/extract`가 회의록을 파싱해 액션아이템을 생성합니다. 재실행해도 같은 항목은 중복 생성되지 않습니다(멱등성).
- **액션아이템 CRUD**: 제목, 담당자, 마감일, 상태(`todo`/`in_progress`/`done`), 우선순위(`low`/`medium`/`high`), 회의 연결. 상태·담당자·기한 초과 여부·회의로 필터링할 수 있습니다.
- **마감 리마인더**: `GET /reminders/due?within_days=N`이 완료되지 않은 항목 중 기한 초과분과 N일 이내 마감분을 마감일 순으로 나눠 반환합니다.
- **통계**: `GET /stats/summary`가 전체/완료 수, 완료율, 기한 초과 수, 상태별·담당자별 개수를 반환합니다.
- **변경 이력**: 생성과 상태 변경을 이력 테이블에 기록하고 `GET /action-items/{id}/history`로 조회합니다.
- **운영 기본기**: `GET /health` 헬스체크, 요청마다 method/path/status/소요시간을 JSON 한 줄로 남기는 구조화 로그, `{"error": {"code": ..., "message": ...}}` 형태의 일관된 오류 응답.

## 아키텍처

```
클라이언트
    │  HTTP (JWT Bearer)
    ▼
FastAPI 앱 (app/main.py)
    ├─ 구조화 로그 미들웨어 / 오류 핸들러 / /health
    ├─ routers/auth.py          회원가입·로그인
    ├─ routers/meetings.py      회의 CRUD + 추출 엔드포인트
    ├─ routers/action_items.py  액션아이템 CRUD + 이력
    ├─ routers/reminders.py     마감 리마인더
    └─ routers/stats.py         통계
    │
    ├─ parser.py     회의록 → 액션아이템 규칙 기반 파서 (순수 함수)
    ├─ auth.py       get_current_user 의존성
    ├─ security.py   bcrypt 해싱, JWT 발급/검증
    ├─ schemas.py    Pydantic v2 요청/응답 스키마
    └─ models.py     SQLAlchemy 2.0 모델 (User/Meeting/ActionItem/History)
    │
    ▼
SQLite (DATABASE_URL로 교체 가능)
```

요청 처리 흐름은 라우터 → `get_current_user`로 사용자 확인 → `user_id` 스코핑 쿼리 → ORM → Pydantic 응답 스키마 순입니다. 추출은 회의록 원문을 파서(순수 함수)에 넣어 후보를 만들고, 기존 항목과 비교해 새 항목만 저장합니다.

## 추출 규칙

회의록을 줄 단위로 읽어 아래 세 가지 패턴 중 하나에 맞는 줄을 액션아이템으로 만듭니다. 어떤 패턴에도 맞지 않는 줄은 건너뜁니다.

| 패턴 | 예시 | 추출 결과 |
| --- | --- | --- |
| 체크박스 | `- [ ] @김광성 API 문서 작성 (마감: 2026-12-20)` | 담당자 김광성, 제목 "API 문서 작성", 마감 2026-12-20 |
| 체크박스 + 우선순위 | `- [ ] 배포 점검 (마감: 2026-12-21) (우선순위: 높음)` | 담당자 없음, 우선순위 high |
| 라벨 형식 | `담당: 김광성 / 할 일: 배포 체크리스트 작성 / 마감: 2026-12-21` | 담당자 김광성, 제목 "배포 체크리스트 작성", 마감 2026-12-21 |
| 한국어 문장 | `김광성님이 12월 20일까지 테스트 코드를 작성하기로 했다` | 담당자 김광성, 제목 "테스트 코드 작성", 마감은 회의 개최 연도의 12월 20일 |

- 체크박스 패턴의 `@담당자`와 `(마감: ...)`, `(우선순위: 낮음/보통/높음)`은 선택 사항입니다.
- 라벨 형식의 `/ 마감: ...`, `/ 우선순위: ...`도 선택 사항입니다.
- 한국어 문장 패턴은 연도가 없으므로 회의 개최일(`held_at`)의 연도를 사용합니다.

## API 예시

```bash
# 회원가입
curl -X POST http://localhost:8000/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email": "alice@example.com", "password": "password123"}'

# 로그인 (OAuth2 password flow: username에 이메일)
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -d 'username=alice@example.com&password=password123' \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# 회의 등록 (회의록 원문 포함)
curl -X POST http://localhost:8000/meetings \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{
    "title": "주간 스프린트 회의",
    "held_at": "2026-12-14T10:00:00",
    "attendees": ["김광성", "이담당"],
    "notes": "- [ ] @김광성 API 문서 작성 (마감: 2026-12-20)\n김광성님이 12월 20일까지 테스트 코드를 작성하기로 했다"
  }'

# 회의록에서 액션아이템 추출 (재실행해도 중복 생성 없음)
curl -X POST http://localhost:8000/meetings/1/extract \
  -H "Authorization: Bearer $TOKEN"
# {"created": [...], "created_count": 2, "skipped_count": 0}

# 상태 변경 (이력에 기록됨)
curl -X PATCH http://localhost:8000/action-items/1 \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"status": "in_progress"}'

# 마감 리마인더 / 통계
curl "http://localhost:8000/reminders/due?within_days=7" -H "Authorization: Bearer $TOKEN"
curl http://localhost:8000/stats/summary -H "Authorization: Bearer $TOKEN"
```

주요 엔드포인트:

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| POST | `/auth/register` | 회원가입 |
| POST | `/auth/login` | 로그인, JWT 발급 |
| POST/GET | `/meetings` | 회의 생성/목록(페이지네이션) |
| GET/PATCH/DELETE | `/meetings/{id}` | 회의 조회/수정/삭제 |
| POST | `/meetings/{id}/extract` | 회의록에서 액션아이템 추출(멱등) |
| POST/GET | `/action-items` | 액션아이템 생성/목록(상태·담당자·기한초과·회의 필터) |
| GET/PATCH/DELETE | `/action-items/{id}` | 액션아이템 조회/수정/삭제 |
| GET | `/action-items/{id}/history` | 생성·상태 변경 이력 |
| GET | `/reminders/due?within_days=N` | 기한 초과 + N일 이내 마감 |
| GET | `/stats/summary` | 완료율·상태별·담당자별 통계 |
| GET | `/health` | 헬스체크 |

## 실행 방법

### 로컬

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

`http://localhost:8000/docs`에서 Swagger UI로 API를 확인할 수 있습니다.

### Docker

```bash
docker compose up --build
```

### 환경 변수

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `SECRET_KEY` | 개발용 기본값 | JWT 서명 키. **운영 환경에서는 반드시 실제 비밀값으로 교체하세요.** |
| `DATABASE_URL` | `sqlite:///./meeting_action_tracker.db` | SQLAlchemy 접속 URL |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | 액세스 토큰 만료 시간(분) |

## 테스트

```bash
pytest        # 27개 테스트
ruff check .  # 린트
```

테스트 범위: 인증(가입/중복/로그인 실패/토큰 없음), 다른 사용자 데이터 접근 시 404, 회의 CRUD와 페이지네이션, 추출 패턴 3종, 추출 멱등성, 회의록 수정 후 재추출, 필터(상태/담당자/기한 초과), 리마인더 그룹핑·정렬, 통계, 변경 이력.

## 설계 결정과 이유

- **규칙 기반 파서를 택한 이유**: 외부 AI API 없이 동작하므로 API 키·비용·네트워크 의존성이 없고, 같은 회의록을 넣으면 항상 같은 결과가 나오는 결정적 동작이라 테스트와 재현이 쉽습니다. 추출 형식을 문서화해 두면 회의록 작성 규칙으로 팀에 공유하기도 좋습니다. 대신 자유 형식 문장은 놓칠 수 있어, 그 한계를 아래에 정직하게 적었습니다.
- **추출 멱등성**: 같은 회의 안에서 (제목, 담당자, 마감일)이 모두 같은 기존 항목이 있으면 건너뜁니다. 회의록을 고친 뒤 추출을 다시 눌러도 새 항목만 추가되므로, 사용자가 중복을 걱정하지 않고 반복 실행할 수 있습니다.
- **`user_id` 스코핑과 404**: 모든 쿼리에 `user_id` 조건을 걸고, 다른 사용자의 리소스는 403이 아닌 404로 응답해 존재 자체를 드러내지 않습니다.
- **회의 삭제 시 액션아이템 유지**: 회의를 지워도 액션아이템은 삭제하지 않고 연결만 해제합니다. 회의 기록이 사라져도 할 일 자체는 남아 추적할 수 있어야 하기 때문입니다.
- **이력 테이블 분리**: 상태 변경을 본 테이블에 덮어쓰지 않고 별도 이력 테이블에 append만 합니다. "언제 누가 완료로 바꿨는가"를 감사할 수 있고, 통계와 별개로 흐름을 복원할 수 있습니다.
- **담당자를 이름 문자열로 저장**: 참석자가 시스템 사용자가 아닐 수 있어 `assignee_name` 문자열로 둡니다. 실제 사내 시스템이라면 사용자 테이블 FK로 바꾸는 것이 다음 단계입니다.

## 한계

- 규칙 기반 파서라 정해진 세 가지 패턴을 벗어난 자유 형식 문장(예: "다음 주까지 누가 좀 봐주세요")은 추출하지 못합니다.
- 한국어 문장 패턴은 "○○님이 M월 D일까지 …하기로 했다" 형태만 지원하고, 연도는 회의 개최 연도로 고정됩니다. 연말 회의에서 다음 해 1월 마감을 적으면 연도가 어긋날 수 있습니다.
- 리마인더는 조회 API만 있고 실제 알림 발송(이메일/메신저)은 없습니다. 스케줄러와 발송 채널 연동이 다음 단계입니다.
- SQLite 단일 파일 DB라 동시 쓰기가 많은 운영 환경에는 맞지 않습니다. `DATABASE_URL`을 PostgreSQL 등으로 교체할 수 있게 해 두었습니다.
- 실제 사용자가 있는 운영 서비스가 아니라 포트폴리오용 개인 프로젝트입니다. 실사용자 피드백 기반 개선 경험은 없습니다.

## AI 코딩 도구 활용 및 검증

이 프로젝트는 AI 코딩 도구 **Muse**를 활용해 생성했습니다. 주제 선정과 요구사항(추출 패턴, 멱등성, 리마인더, 통계, 이력, 운영 로그)은 사람이 정하고, 코드 작성은 Muse가 맡았으며, 생성된 코드는 아래 방법으로 검증했습니다.

- **자동화 테스트**: pytest 27개 테스트로 인증, 사용자 스코핑(교차 접근 404), 회의 CRUD, 추출 패턴 3종, 추출 멱등성, 필터/기한 초과, 리마인더, 통계, 이력을 검증했습니다.
- **린트**: Ruff 검사 통과.
- **실행 스모크 테스트**: uvicorn으로 실제 서버를 띄워 `/health`, 회원가입/로그인, 회의 등록, 추출, 재추출 시 중복 없음(`created_count: 0, skipped_count: 2`), 통계, 오류 응답 형식을 curl로 확인했습니다.

AI가 생성한 코드를 그대로 믿지 않고 테스트와 실제 실행으로 동작을 확인한 뒤에야 완성으로 간주했습니다.

## 기술 스택

Python 3.12, FastAPI, SQLAlchemy 2.0, SQLite, Pydantic v2, JWT(python-jose, HS256), bcrypt(passlib), pytest, Ruff, Docker

## 라이선스

MIT
