# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**mcp-vaction** is a Python-based MCP (Model Context Protocol) server for processing vacation/leave request documents.

The project processes Korean vacation request forms (휴가신청서) stored as Word documents (.docx).

## Environment Setup

- **Python Version**: 3.13+
- **Virtual Environment**: `.venv/` (already configured)
- **Package Manager**: uv (based on pyproject.toml)

Activate the virtual environment:
```bash
source .venv/bin/activate
```

## Test Data

The `test_data/` directory contains sample Korean vacation request Word documents with the naming pattern:
- `YYYYMMDD_{duration}일_휴가신청서_{name}.docx`
- Example: `20250106_1.5일_휴가신청서_홍길동.docx` (January 6, 2025, 1.5 days leave)

## Development Status

**Status**: ✅ Fully Implemented (v0.1.0)

### Core Features Implemented
- ✅ Natural language processing for Korean vacation requests
- ✅ Date parsing (4-digit/2-digit year, relative dates)
- ✅ Date range parsing ("부터...까지" pattern)
- ✅ Duration parsing (full day, half day, numeric days)
- ✅ Reason extraction with default fallback
- ✅ Auto-fill Word document templates
- ✅ MCP server with 2 tools:
  - `calculate_total_vacation_days()`: Calculate total vacation days
  - `create_vacation_request()`: Generate vacation request documents

### Test Coverage
- **36 unit tests** (all passing)
- **61% code coverage**
- Test execution time: 0.40s

### Recent Updates (2025-10-23)
1. Added date range parsing ("12월31일부터 1월 2일까지")
2. Added 2-digit year support ('26년' → 2026)
3. Enhanced date validation with user-friendly error messages
4. Added automatic reason extraction and form filling
5. Improved duration parsing to handle date ranges

## Key Files

### Source Code
- `src/mcp_vaction/server.py` (257 statements)
  - Main MCP server implementation
  - 4 parsing functions + 2 MCP tools

- `src/mcp_vaction/parser.py` (33 statements)
  - Filename parsing utilities

### Tests
- `tests/test_parser.py` (36 test cases)
  - Unit tests for all parsing functions
  - Edge case and error handling tests

### Documentation
- `README.md`: User guide and API documentation
- `CHANGELOG.md`: Detailed change history
- `DEVELOPMENT.md`: Developer guide and debugging tips
- `CLAUDE.md`: This file (project context for Claude Code)

## Development Workflow

### Running Tests
```bash
uv run pytest                    # Run all tests
uv run pytest -v                 # Verbose mode
uv run pytest --cov              # With coverage
```

### Starting MCP Server
```bash
uv run mcp dev src/mcp_vaction/server.py  # Development mode
```

### Creating Vacation Request
```python
# Natural language input examples
"26년10월23일 하루 휴가 신청서 작성해줘. 이유는 가족 여행이야"
"12월31일부터 1월 2일까지 2일 휴가"
"오늘 오후 휴가"
```

## Parsing Logic Overview

### Date Parsing Priority
1. **Date range** ("X월 Y일부터 M월 D일까지") → Returns (start, end, None)
2. **Single date with year** ("2026년 10월 23일") → Returns (date, None)
3. **Single date** ("10월 23일") → Infers year based on context
4. **Relative date** ("오늘", "내일") → Returns today/tomorrow

### Year Inference Rules
- If parsed date is in the past → Add 1 year
- 2-digit year → Current century (2000s)
- Cross-year date range (Dec → Jan) → Automatic year increment

### Duration Parsing
- Date range with explicit duration → Use provided duration
- Date range without duration → Calculate from date difference
- Single date with duration → Use provided duration

## Known Issues & Limitations

### Resolved
- ✅ Date range parsing with year boundary (Dec 31 → Jan 2)
- ✅ 2-digit year support
- ✅ Duration vs date confusion in parsing
- ✅ Multi-user support (name extracted from template filename)

### Current Limitations
- Template must follow specific format (`_휴가신청서_{이름}.docx`)
- Korean language only
- No calendar/holiday integration (user provides actual vacation days)

## Future Development

See [DEVELOPMENT.md](DEVELOPMENT.md) for:
- Detailed parsing logic
- Debugging techniques
- Testing strategies
- Performance considerations
