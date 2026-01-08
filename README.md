# mcp-vaction

한국어 휴가 신청서 문서를 처리하는 MCP(Model Context Protocol) 서버입니다.

## 📚 문서

- **[CHANGELOG.md](CHANGELOG.md)** - 변경 이력 및 릴리스 노트
- **[DEVELOPMENT.md](DEVELOPMENT.md)** - 개발자 가이드 (파싱 로직, 디버깅, 테스트)
- **[CLAUDE.md](CLAUDE.md)** - 프로젝트 컨텍스트 (Claude Code용)

## 기능

- 휴가 신청서 파일명에서 휴가 정보 자동 추출
- 총 휴가 사용 일수 계산
- 개별 휴가 신청 내역 조회

## 설치

```bash
# 의존성 설치
uv sync

# 패키지 설치 (선택사항)
uv pip install -e .
```

## 파일명 형식

휴가 신청서 파일은 다음 형식을 따라야 합니다:

```
YYYYMMDD_X일_휴가신청서_이름.docx
```

예시:
- `20250106_1.5일_휴가신청서_홍길동.docx` - 2025년 1월 6일, 1.5일
- `20250217_0.5일_휴가신청서_홍길동.docx` - 2025년 2월 17일, 0.5일
- `20250407_1일_휴가신청서_홍길동.docx` - 2025년 4월 7일, 1일

## MCP 서버 실행

### 개발 모드 (MCP Inspector 사용)

```bash
uv run mcp dev src/mcp_vaction/server.py
```

### 직접 실행

```bash
uv run python src/mcp_vaction/server.py
```

또는 Python 모듈로 실행:

```bash
uv run python -m mcp_vaction.server
```

### 환경 변수 설정

템플릿 파일 경로와 출력 디렉토리를 환경 변수로 설정할 수 있습니다:

| 환경 변수 | 설명 | 기본값 |
|----------|------|--------|
| `VACATION_TEMPLATE_PATH` | 휴가 신청서 템플릿 파일 경로 | `test_data/_휴가신청서_홍길동.docx` |
| `VACATION_OUTPUT_DIR` | 생성된 문서 저장 디렉토리 | `test_data/` |

**로컬 실행 시 (.env 파일 사용):**

```bash
# .env 파일 생성
cp .env.example .env

# .env 파일 수정
VACATION_TEMPLATE_PATH=/path/to/your/template.docx
VACATION_OUTPUT_DIR=/path/to/output
```

**Claude Desktop 설정 (claude_desktop_config.json):**

```json
{
  "mcpServers": {
    "mcp-vaction": {
      "command": "uv",
      "args": ["run", "python", "-m", "mcp_vaction.server"],
      "env": {
        "VACATION_TEMPLATE_PATH": "/Users/yourname/Documents/휴가신청서_템플릿.docx",
        "VACATION_OUTPUT_DIR": "/Users/yourname/Documents/vacation_requests"
      }
    }
  }
}
```

## MCP 도구

### 1. calculate_total_vacation_days

`test_data/` 폴더의 모든 휴가 신청서를 분석하여 총 휴가 사용 일수를 계산합니다.

**입력**: 없음

**출력 예시**:
```
휴가 신청서 분석 결과
==================================================

- 2025년 01월 06일: 1.5일 (홍길동)
- 2025년 02월 17일: 0.5일 (홍길동)
- 2025년 04월 07일: 1.0일 (홍길동)

==================================================
총 휴가 사용 일수: 3.0일
총 파일 개수: 3개
```

### 2. create_vacation_request

자연어로 휴가 신청 요청을 받아 휴가 신청서 문서를 생성합니다.

**입력**:
- `request_text` (str): 한국어 자연어 요청

**지원하는 표현**:
- 날짜: "10월23일", "10월 23일", "오늘", "내일"
- 기간: "하루", "1일", "2일", "오후", "오전", "반차" (0.5일)
- 패턴: "X월 Y일부터 Z일"

**사용 예시**:
```
입력: "10월23일 하루 휴가 신청서 작성해줘"
출력:
휴가 신청서 생성 완료
==================================================

파일명: 20251023_1.0일_휴가신청서_홍길동.docx
저장 위치: /path/to/test_data/20251023_1.0일_휴가신청서_홍길동.docx

파싱 정보:
  - 날짜: 2025년 10월 23일
  - 기간: 1.0일
  - 신청자: 홍길동

==================================================
```

**추가 예시**:
- "오늘 오후 휴가 신청서 작성해줘" → `20251023_0.5일_휴가신청서_홍길동.docx`
- "10월 9일부터 2일 휴가 신청서 작성해줘" → `20251009_2.0일_휴가신청서_홍길동.docx`

## 개발

### 프로젝트 구조

```
mcp-vaction/
├── src/
│   └── mcp_vaction/
│       ├── __init__.py
│       ├── parser.py      # 파일명 파싱 로직
│       └── server.py      # MCP 서버 구현
├── tests/                 # 유닛 테스트
│   ├── __init__.py
│   └── test_parser.py     # 파싱 함수 테스트
├── test_data/             # 휴가 신청서 샘플 파일
├── pyproject.toml
└── README.md
```

### 테스트 실행

유닛 테스트 실행:

```bash
# pytest 설치
uv pip install pytest pytest-cov

# 모든 테스트 실행
uv run pytest

# verbose 모드
uv run pytest -v

# 커버리지 포함
uv run pytest --cov=src/mcp_vaction --cov-report=term-missing

# 특정 테스트만 실행
uv run pytest tests/test_parser.py::TestParseDateKorean
```

테스트 커버리지 (36개 테스트, 61% 커버리지):
- `parse_date_korean()` - 날짜 파싱 (4자리/2자리 년도, 상대 날짜, 오류 처리)
- `parse_date_range_korean()` - 날짜 범위 파싱 (연말-연초, 유효성 검증)
- `parse_duration_korean()` - 기간 파싱 (하루, 반차, 숫자 일수, 날짜 범위 처리)
- `parse_reason_korean()` - 신청 사유 파싱
- `parse_vacation_filename()` - 파일명 파싱
- `calculate_total_days()` - 총 일수 계산

### 파서 사용 예제

```python
from pathlib import Path
from mcp_vaction.parser import get_vacation_requests, calculate_total_days

# 휴가 신청서 가져오기
test_data_dir = Path("test_data")
requests = get_vacation_requests(test_data_dir)

# 총 일수 계산
total = calculate_total_days(requests)
print(f"총 휴가: {total}일")

# 개별 내역 출력
for req in requests:
    print(f"{req.date.strftime('%Y-%m-%d')}: {req.days}일 - {req.name}")
```

## 기술 스택

- Python 3.13+
- MCP SDK (Model Context Protocol)
- uv (패키지 관리)

## 라이선스

MIT
