"""회의록에서 액션아이템을 뽑는 결정적(deterministic) 규칙 기반 파서.

외부 AI API나 API 키 없이 동작합니다. 같은 회의록을 넣으면 항상 같은
결과가 나오므로 테스트와 재현이 쉽고, 추출 멱등성의 전제가 됩니다.
지원 패턴은 README의 "추출 규칙" 표와 동일합니다.
"""

import re
from dataclasses import dataclass
from datetime import date

PRIORITY_WORDS = {"낮음": "low", "보통": "medium", "높음": "high"}


@dataclass
class ParsedItem:
    title: str
    assignee_name: str | None = None
    due_date: date | None = None
    priority: str = "medium"


# 패턴 1: 체크박스
#   - [ ] @김광성 API 문서 작성 (마감: 2026-12-20)
#   - [ ] 배포 체크리스트 작성 (마감: 2026-12-21) (우선순위: 높음)
_CHECKBOX = re.compile(
    r"^\s*[-*]\s*\[[ xX]\]\s*"
    r"(?:@(?P<assignee>\S+)\s+)?"
    r"(?P<title>.+?)"
    r"(?:\s*\(마감:\s*(?P<due>\d{4}-\d{2}-\d{2})\))?"
    r"(?:\s*\(우선순위:\s*(?P<priority>낮음|보통|높음)\))?"
    r"\s*$"
)

# 패턴 2: 라벨 형식
#   담당: 김광성 / 할 일: 배포 체크리스트 작성 / 마감: 2026-12-21
_LABELED = re.compile(
    r"^\s*담당:\s*(?P<assignee>[^/]+?)\s*/\s*할 일:\s*(?P<title>[^/]+?)"
    r"(?:\s*/\s*마감:\s*(?P<due>\d{4}-\d{2}-\d{2}))?"
    r"(?:\s*/\s*우선순위:\s*(?P<priority>낮음|보통|높음))?"
    r"\s*$"
)

# 패턴 3: 한국어 문장 형식 (연도는 회의 개최일에서 가져옴)
#   김광성님이 12월 20일까지 테스트 코드를 작성하기로 했다
#   김광성님이 12월 20일까지 배포 점검하기로 했다
_SENTENCE = re.compile(
    r"^\s*(?P<assignee>[가-힣]{2,4})님이\s+"
    r"(?P<month>\d{1,2})월\s*(?P<day>\d{1,2})일까지\s+"
    r"(?P<body>.+?)\s*하기로\s*했다\.?\s*$"
)
# 문장 본문에서 "목적어 + 동사"를 제목으로 다듬기 위한 보조 패턴
#   "테스트 코드를 작성" -> "테스트 코드 작성"
_OBJECT_VERB = re.compile(r"^(?P<object>.+?)(?:을|를)\s+(?P<verb>\S+)$")


def _parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _clean_title(raw: str) -> str:
    return re.sub(r"\s+", " ", raw).strip(" .")


def parse_notes(notes: str, held_at_year: int) -> list[ParsedItem]:
    """회의록 원문을 줄 단위로 파싱해 액션아이템 후보 목록을 반환합니다.

    어떤 패턴에도 맞지 않는 줄은 조용히 건너뜁니다(자유 형식 문장은
    놓칠 수 있다는 한계는 README에 명시).
    """
    items: list[ParsedItem] = []
    for line in (notes or "").splitlines():
        if not line.strip():
            continue
        item = (
            _match_checkbox(line)
            or _match_labeled(line)
            or _match_sentence(line, held_at_year)
        )
        if item is not None and item.title:
            items.append(item)
    return items


def _match_checkbox(line: str) -> ParsedItem | None:
    match = _CHECKBOX.match(line)
    if match is None:
        return None
    return ParsedItem(
        title=_clean_title(match.group("title")),
        assignee_name=match.group("assignee"),
        due_date=_parse_iso_date(match.group("due")),
        priority=PRIORITY_WORDS.get(match.group("priority") or "", "medium"),
    )


def _match_labeled(line: str) -> ParsedItem | None:
    match = _LABELED.match(line)
    if match is None:
        return None
    return ParsedItem(
        title=_clean_title(match.group("title")),
        assignee_name=match.group("assignee").strip() or None,
        due_date=_parse_iso_date(match.group("due")),
        priority=PRIORITY_WORDS.get(match.group("priority") or "", "medium"),
    )


def _match_sentence(line: str, held_at_year: int) -> ParsedItem | None:
    match = _SENTENCE.match(line)
    if match is None:
        return None
    try:
        due = date(held_at_year, int(match.group("month")), int(match.group("day")))
    except ValueError:
        return None
    body = _clean_title(match.group("body"))
    object_verb = _OBJECT_VERB.match(body)
    if object_verb is not None:
        title = f"{object_verb.group('object')} {object_verb.group('verb')}"
    else:
        title = body
    return ParsedItem(
        title=_clean_title(title),
        assignee_name=match.group("assignee"),
        due_date=due,
    )
