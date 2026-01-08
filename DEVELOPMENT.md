# Development Guide

mcp-vaction 프로젝트의 개발 가이드입니다.

## 목차
- [개발 환경 설정](#개발-환경-설정)
- [코드 구조](#코드-구조)
- [파싱 로직 상세](#파싱-로직-상세)
- [테스트 가이드](#테스트-가이드)
- [디버깅 팁](#디버깅-팁)
- [알려진 이슈](#알려진-이슈)

---

## 개발 환경 설정

### 필수 요구사항
- Python 3.13+
- uv (패키지 매니저)
- Word 문서 편집 도구 (문서 확인용)

### 초기 설정
```bash
# 프로젝트 클론
git clone <repository-url>
cd mcp-vaction

# 가상 환경 활성화
source .venv/bin/activate

# 의존성 설치
uv sync

# 개발 모드 설치
uv pip install -e .

# 테스트 도구 설치
uv pip install pytest pytest-cov
```

### MCP Inspector로 개발
```bash
# MCP Inspector 실행 (개발 모드)
uv run mcp dev src/mcp_vaction/server.py
```

---

## 코드 구조

### 디렉토리 구조
```
mcp-vaction/
├── src/mcp_vaction/
│   ├── __init__.py           # 패키지 초기화
│   ├── parser.py             # 파일명 파싱 유틸리티
│   └── server.py             # 메인 MCP 서버 (457줄)
│       ├── parse_date_korean()          # 단일 날짜 파싱
│       ├── parse_date_range_korean()    # 날짜 범위 파싱
│       ├── parse_duration_korean()      # 기간 파싱
│       ├── parse_reason_korean()        # 신청 사유 파싱
│       └── create_vacation_request()    # 휴가 신청서 생성
│
├── tests/
│   └── test_parser.py        # 유닛 테스트 (36개)
│
├── test_data/                # Word 문서 샘플
│   ├── _휴가신청서_홍길동.docx   # 템플릿
│   └── YYYYMMDD_X일_휴가신청서_홍길동.docx
│
└── docs/
    ├── CHANGELOG.md          # 변경 로그
    └── DEVELOPMENT.md        # 이 문서
```

### 주요 모듈 설명

#### `server.py` (257 statements)
- **MCP 도구**: 2개
  - `calculate_total_vacation_days()`: 총 휴가 일수 계산
  - `create_vacation_request()`: 휴가 신청서 생성

- **파싱 함수**: 4개
  - `parse_date_korean()`: 단일 날짜 파싱 (75 lines)
  - `parse_date_range_korean()`: 날짜 범위 파싱 (67 lines)
  - `parse_duration_korean()`: 기간 파싱 (48 lines)
  - `parse_reason_korean()`: 신청 사유 파싱 (34 lines)

---

## 파싱 로직 상세

### 1. 날짜 파싱 (`parse_date_korean`)

**처리 순서**:
1. 상대 날짜 체크 ("오늘", "내일")
2. 4자리 년도 파싱 (`\d{4}년`)
3. 2자리 년도 파싱 (`\d{2}년`) → 현재 세기 기준 변환
4. 년도 없는 날짜 (`\d{1,2}월`) → 맥락 기반 년도 추론

**년도 추론 로직**:
```python
# 기준: 2025년 10월 23일
current_date = datetime(2025, 10, 23)

# 미래 날짜 → 현재 년도
"12월 25일" → 2025년 12월 25일

# 과거 날짜 → 다음 년도
"1월 6일"   → 2026년 1월 6일
"10월 9일"  → 2026년 10월 9일
```

**유효성 검증**:
- 월: 1~12
- 일: 1~31
- 실제 달력 날짜 (예: 2월 30일 → 에러)

**반환값**: `tuple[datetime | None, str | None]`
- 성공: `(datetime 객체, None)`
- 실패: `(None, "에러 메시지")`

---

### 2. 날짜 범위 파싱 (`parse_date_range_korean`)

**패턴**: `(\d{1,2})월\s*(\d{1,2})일\s*부터\s*(\d{1,2})월\s*(\d{1,2})일\s*까지`

**예시**:
```python
# 같은 년도 내
"10월 9일부터 10월 10일까지" → (2026-10-09, 2026-10-10)

# 연말-연초
"12월31일부터 1월 2일까지"  → (2025-12-31, 2026-01-02)
```

**년도 결정 로직**:
```python
# 1. 시작일 년도 결정
start_year = current_date.year
if start_date < current_date:
    start_year += 1

# 2. 종료일 년도 결정
end_year = start_year
if end_month < start_month:  # 연말-연초
    end_year += 1
```

**주의사항**:
- 종료일이 시작일보다 앞서면 에러
- 날짜 범위가 없으면 `(None, None, None)` 반환

**반환값**: `tuple[datetime | None, datetime | None, str | None]`

---

### 3. 기간 파싱 (`parse_duration_korean`)

**처리 우선순위**:
1. 반차 표현: "오전", "오후", "반차" → 0.5
2. "하루" → 1.0
3. 날짜 범위 패턴 ("부터...까지") 감지
   - 명시적 일수 있음: 추출
   - 명시적 일수 없음: None 반환 (날짜 차이로 계산)
4. 일반 숫자 + "일" 패턴

**날짜 범위 처리**:
```python
# Case 1: 날짜 범위 + 명시적 일수
"12월31일부터 1월 2일까지 2일 휴가" → 2.0

# Case 2: 날짜 범위만
"12월31일부터 1월 2일까지"         → None (date range로 계산)

# Case 3: 단일 날짜 + 일수
"12월31일 2일 휴가"                → 2.0
```

**컨텍스트 기반 파싱**:
```python
# 패턴: \d+(?:\.\d+)?\s*일(?:\s|$|휴가|신청|연차|간)
# 키워드 뒤에 있는 "일"만 매칭 → 날짜와 구분

"10월 10일 1일 휴가" → 1.0  (맨 뒤 "1일" 매칭)
"10월 10일부터"      → None (날짜 범위 패턴)
```

**반환값**: `float | None`

---

### 4. 신청 사유 파싱 (`parse_reason_korean`)

**패턴** (우선순위 순):
```python
patterns = [
    r'이유는?\s*[:：]?\s*([^.。!!\n]+)',   # 이유는 X / 이유: X
    r'이유\s*[:：]\s*([^.。!!\n]+)',        # 이유: X
    r'사유는?\s*[:：]?\s*([^.。!!\n]+)',   # 사유는 X / 사유: X
    r'사유\s*[:：]\s*([^.。!!\n]+)',        # 사유: X
]
```

**후처리**:
- 조사 제거: "이야", "야", "입니다"
- 공백 및 마침표 정리

**기본값**: "개인 사유"

**예시**:
```python
"이유는 가족 여행이야"     → "가족 여행"
"사유는 병원 진료입니다"   → "병원 진료"
"10월 23일 하루 휴가"      → "개인 사유"
```

**반환값**: `str` (항상 문자열 반환)

---

### 5. 휴가 신청서 생성 (`create_vacation_request`)

**처리 플로우**:
```
1. parse_date_range_korean() 시도
   ├─ 성공 → start_date, end_date 사용
   └─ 실패 → parse_date_korean() 호출
       └─ end_date = start_date + duration 계산

2. parse_duration_korean() 호출
   ├─ 값 있음 → 사용
   └─ 값 없음 → 날짜 차이로 계산

3. parse_reason_korean() 호출
   └─ 항상 값 반환 (기본값: "개인 사유")

4. Word 문서 생성
   ├─ 템플릿 복사
   ├─ 날짜 필드 교체
   ├─ 일수 필드 교체
   └─ 신청 사유 입력
```

**우선순위 정책**:

| 입력 | 종료일 | 일수 |
|-----|-------|------|
| "12월31일부터 1월2일까지 2일" | 1/2 (명시) | 2일 (입력) |
| "12월31일부터 1월2일까지" | 1/2 (명시) | 3일 (계산) |
| "12월31일 2일" | 계산 | 2일 (입력) |

**Word 문서 수정**:
```python
# Table 1 (휴가 정보 테이블)
Row 3, Cell 1: 기간 필드
  "202_ 년 ___월 ___일 ~\n202__ 년 ___월 ___일 까지"
  → "2025년 12월 31일 ~\n2026년 1월 2일 까지"

Row 3, Cell 4: 일수 필드
  "      일간"
  → "      2.0일간"

Row 4, Cell 1: 신청 사유 필드
  (빈칸)
  → "가족 여행"
```

---

## 테스트 가이드

### 테스트 실행
```bash
# 모든 테스트 실행
uv run pytest

# verbose 모드
uv run pytest -v

# 커버리지 포함
uv run pytest --cov=src/mcp_vaction --cov-report=term-missing

# 특정 테스트 클래스만
uv run pytest tests/test_parser.py::TestParseDateRangeKorean

# 특정 테스트 함수만
uv run pytest tests/test_parser.py::TestParseDateKorean::test_two_digit_year
```

### 테스트 작성 가이드

#### 날짜 파싱 테스트
```python
def test_my_date_parsing(self):
    """테스트 설명"""
    current_date = datetime(2025, 10, 23)

    result, error = parse_date_korean("입력 텍스트", current_date)

    assert result == datetime(2026, 1, 2)
    assert error is None
```

#### 날짜 범위 테스트
```python
def test_my_date_range(self):
    """테스트 설명"""
    current_date = datetime(2025, 10, 23)

    start, end, error = parse_date_range_korean("12월31일부터 1월 2일까지", current_date)

    assert start == datetime(2025, 12, 31)
    assert end == datetime(2026, 1, 2)
    assert error is None
```

#### 에러 케이스 테스트
```python
def test_invalid_date(self):
    """잘못된 날짜 처리 테스트"""
    current_date = datetime(2025, 10, 23)

    result, error = parse_date_korean("2월 30일", current_date)

    assert result is None
    assert "유효하지 않은 날짜" in error
```

### 테스트 커버리지 목표
- **전체**: 60% 이상
- **파싱 함수**: 90% 이상
- **핵심 로직**: 100%

---

## 디버깅 팁

### 1. 파싱 결과 확인
```python
# 대화형 테스트
uv run python -c "
import sys
sys.path.insert(0, 'src')
from mcp_vaction.server import parse_date_korean
from datetime import datetime

current = datetime(2025, 10, 23)
result, error = parse_date_korean('26년10월23일', current)
print(f'Result: {result}')
print(f'Error: {error}')
"
```

### 2. Word 문서 내용 확인
```python
# 문서 내용 읽기
uv run python -c "
from docx import Document
from pathlib import Path

doc = Document('test_data/20251231_2.0일_휴가신청서_홍길동.docx')
table = doc.tables[1]

# 기간 확인
print('기간:', table.rows[3].cells[1].text)

# 일수 확인
print('일수:', table.rows[3].cells[4].text)

# 신청 사유 확인
print('신청 사유:', table.rows[4].cells[1].text)
"
```

### 3. 정규식 패턴 테스트
```python
import re

text = "12월31일부터 1월 2일까지"
pattern = r'(\d{1,2})월\s*(\d{1,2})일\s*부터\s*(\d{1,2})월\s*(\d{1,2})일\s*까지'

match = re.search(pattern, text)
if match:
    print(f'Groups: {match.groups()}')
else:
    print('No match')
```

### 4. 로깅 추가
```python
# server.py 함수 내에 임시 디버깅 추가
def parse_date_korean(text: str, current_date: datetime = None):
    print(f"[DEBUG] Input: {text}")
    print(f"[DEBUG] Current date: {current_date}")
    # ... 나머지 코드
```

---

## 알려진 이슈

### 1. 날짜 파싱 엣지 케이스
- **이슈**: 2자리 년도가 00-99 범위를 벗어나는 경우
- **상태**: 정규식으로 자동 검증됨
- **해결 방법**: N/A

### 2. Word 문서 셀 병합
- **이슈**: 템플릿에서 셀이 병합되어 있으면 인덱스가 달라질 수 있음
- **상태**: 현재 템플릿은 병합 없음
- **해결 방법**: 템플릿 변경 시 주의

### 3. 파일명 중복
- **이슈**: 같은 날짜/일수의 문서를 여러 번 생성하면 덮어쓰기
- **상태**: 의도된 동작 (테스트 용이성)
- **해결 방법**: 프로덕션에서는 타임스탬프 추가 고려

### 4. 테스트 데이터
- **이슈**: test_data/ 디렉토리의 문서가 테스트 실행 시 변경됨
- **상태**: 템플릿만 보존되면 OK
- **해결 방법**: CI/CD에서 test_data/ 복원 또는 무시

---

## 성능 최적화

### 현재 성능
- **테스트 실행**: 0.40초 (36개 테스트)
- **문서 생성**: ~50-100ms/파일
- **파싱 성능**: <1ms (무시 가능)

### 최적화 가능 영역
1. **Word 문서 I/O**: 캐싱 고려 (템플릿)
2. **정규식 컴파일**: 모듈 레벨에서 미리 컴파일
3. **테스트 병렬화**: pytest-xdist 활용

---

## 코딩 스타일 가이드

### Python 스타일
- PEP 8 준수
- Type hints 사용 (Python 3.13+)
- Docstring 작성 (Google 스타일)

### 네이밍 컨벤션
```python
# 함수: snake_case
def parse_date_korean(text: str) -> tuple:
    pass

# 클래스: PascalCase
class VacationRequest:
    pass

# 상수: UPPER_SNAKE_CASE
TEST_DATA_DIR = Path("test_data")

# 변수: snake_case
vacation_date = datetime.now()
```

### 에러 메시지 형식
```python
# 명확한 원인 + 예시 제공
return f"""[날짜 입력 오류]

{error_msg}

올바른 날짜 형식으로 다시 입력해주세요.
예시: '10월 23일 하루 휴가', '2026년 1월 6일 하루 휴가'"""
```

---

## 배포 체크리스트

### 릴리스 전 확인사항
- [ ] 모든 테스트 통과 (`pytest`)
- [ ] 커버리지 60% 이상
- [ ] 타입 체크 (`mypy` - 선택사항)
- [ ] README.md 업데이트
- [ ] CHANGELOG.md 업데이트
- [ ] 버전 번호 업데이트 (pyproject.toml)

### Git 워크플로우
```bash
# 1. 변경사항 확인
git status
git diff

# 2. 테스트 실행
uv run pytest

# 3. 커밋
git add .
git commit -m "Description with co-author"

# 4. 푸시 (필요시)
git push origin main
```

---

## 참고 자료

### 내부 문서
- [README.md](README.md): 사용자 가이드
- [CHANGELOG.md](CHANGELOG.md): 변경 이력
- [CLAUDE.md](CLAUDE.md): 프로젝트 컨텍스트

### 외부 문서
- [python-docx Documentation](https://python-docx.readthedocs.io/)
- [MCP SDK Documentation](https://modelcontextprotocol.io/)
- [pytest Documentation](https://docs.pytest.org/)

### 관련 이슈
- 날짜 범위 파싱: #1 (해결됨)
- 2자리 년도 지원: #2 (해결됨)
- 신청 사유 자동 입력: #3 (해결됨)

---

## 문의 및 기여

### 버그 리포트
- GitHub Issues 활용
- 재현 가능한 예시 포함
- 테스트 케이스 추가 권장

### 기여 방법
1. Fork 생성
2. Feature 브랜치 생성
3. 변경사항 + 테스트 추가
4. Pull Request 생성

---

**마지막 업데이트**: 2025-10-23
**작성자**: Claude Code
