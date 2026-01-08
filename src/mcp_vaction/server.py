"""MCP server for vacation request processing."""

import os
import re
import shutil
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import holidays
from docx import Document
from mcp.server.fastmcp import FastMCP


# Path to test_data directory (relative to project root)
PROJECT_ROOT = Path(__file__).parent.parent.parent
TEST_DATA_DIR = PROJECT_ROOT / "test_data"

# Environment variables for configuration
TEMPLATE_PATH = Path(os.getenv(
    "VACATION_TEMPLATE_PATH",
    str(TEST_DATA_DIR / "_휴가신청서_홍길동.docx")
))
OUTPUT_DIR = Path(os.getenv(
    "VACATION_OUTPUT_DIR",
    str(TEST_DATA_DIR)
))

# Korean holidays instance (initialized once for performance)
KR_HOLIDAYS = holidays.SouthKorea()


@dataclass
class VacationRequest:
    """Represents a parsed vacation request."""

    date: datetime
    days: float
    name: str
    filename: str


def parse_vacation_filename(filename: str) -> VacationRequest | None:
    """
    Parse vacation request information from filename.

    Expected format: YYYYMMDD_X일_휴가신청서_이름.docx
    Example: 20250106_1.5일_휴가신청서_홍길동.docx

    Args:
        filename: The filename to parse

    Returns:
        VacationRequest object if parsing successful, None otherwise
    """
    # Normalize filename to NFC form (for macOS compatibility)
    filename = unicodedata.normalize('NFC', filename)

    # Pattern: YYYYMMDD_X일_휴가신청서_이름.docx
    pattern = r'(\d{8})_([\d.]+)일_휴가신청서_(.+)\.docx'

    match = re.match(pattern, filename)
    if not match:
        return None

    date_str, days_str, name = match.groups()

    try:
        # Parse date
        date = datetime.strptime(date_str, '%Y%m%d')

        # Parse days (can be float like 1.5)
        days = float(days_str)

        return VacationRequest(
            date=date,
            days=days,
            name=name,
            filename=filename
        )
    except (ValueError, TypeError):
        return None


def get_vacation_requests(directory: Path) -> list[VacationRequest]:
    """
    Get all vacation requests from .docx files in a directory.

    Args:
        directory: Path to directory containing vacation request files

    Returns:
        List of VacationRequest objects
    """
    vacation_requests = []

    for file_path in directory.glob('*.docx'):
        request = parse_vacation_filename(file_path.name)
        if request:
            vacation_requests.append(request)

    return vacation_requests


def extract_name_from_template(template_path: Path) -> str | None:
    """
    Extract name from template filename.

    Expected format: _휴가신청서_{name}.docx
    Example: _휴가신청서_홍길동.docx -> "홍길동"

    Args:
        template_path: Path to template file

    Returns:
        Extracted name or None if pattern doesn't match
    """
    # Normalize filename to NFC form (for macOS compatibility)
    filename = unicodedata.normalize('NFC', template_path.name)

    # Pattern: _휴가신청서_{name}.docx
    pattern = r'_휴가신청서_(.+)\.docx$'

    match = re.match(pattern, filename)
    if match:
        return match.group(1)

    return None


def calculate_total_days(requests: list[VacationRequest]) -> float:
    """
    Calculate total vacation days from a list of requests.

    Args:
        requests: List of VacationRequest objects

    Returns:
        Total vacation days
    """
    return sum(request.days for request in requests)


def calculate_business_days(start_date: datetime, end_date: datetime) -> int:
    """
    Calculate the number of business days (weekdays) between two dates, inclusive.

    This function excludes weekends (Saturday=5, Sunday=6) and Korean public holidays from the count.

    Args:
        start_date: Start date (inclusive)
        end_date: End date (inclusive)

    Returns:
        Number of business days (excluding weekends and holidays)

    Examples:
        >>> calculate_business_days(datetime(2025, 1, 6), datetime(2025, 1, 10))
        5  # Mon-Fri (all weekdays, no holidays)

        >>> calculate_business_days(datetime(2025, 1, 4), datetime(2025, 1, 5))
        0  # Sat-Sun (all weekend)

        >>> calculate_business_days(datetime(2025, 1, 1), datetime(2025, 1, 3))
        2  # Wed(1/1 holiday), Thu(1/2), Fri(1/3) → only Thu+Fri count
    """
    if end_date < start_date:
        return 0

    business_days = 0
    current_date = start_date

    while current_date <= end_date:
        # weekday(): Monday=0, Tuesday=1, ..., Saturday=5, Sunday=6
        # Check if it's a weekday (Mon-Fri) AND not a holiday
        if current_date.weekday() < 5 and current_date.date() not in KR_HOLIDAYS:
            business_days += 1
        current_date += timedelta(days=1)

    return business_days


def calculate_business_days_with_half_day(
    start_date: datetime,
    end_date: datetime,
    start_time: str | None = None,
    end_time: str | None = None
) -> float:
    """
    Calculate vacation days considering half-day periods (오전/오후).

    Logic:
    - If same date: calculate based on time indicators
    - If different dates:
      - Start day: full day if no start_time, else 0.5
      - Middle days: count business days
      - End day: full day if no end_time, else 0.5

    Args:
        start_date: Start date
        end_date: End date
        start_time: "오전" or "오후" for start date, None for full day
        end_time: "오전" or "오후" for end date, None for full day

    Returns:
        Total vacation days as float

    Examples:
        >>> calculate_business_days_with_half_day(datetime(2025, 1, 2), datetime(2025, 1, 2), "오후", None)
        0.5  # 1/2 오후 only

        >>> calculate_business_days_with_half_day(datetime(2025, 1, 2), datetime(2025, 1, 10), "오후", "오전")
        6.0  # 1/2 오후(0.5) + 1/3~1/9(5 business days) + 1/10 오전(0.5)
    """
    if end_date < start_date:
        return 0.0

    # Special case: same day
    if start_date == end_date:
        # Check if it's a business day (weekday AND not holiday)
        is_business_day = start_date.weekday() < 5 and start_date.date() not in KR_HOLIDAYS

        if not is_business_day:
            return 0.0

        # Both 오전 and 오후 specified on same day = full day
        if start_time and end_time and start_time != end_time:
            return 1.0
        # Only one half specified
        if start_time or end_time:
            return 0.5
        # No time specified = full day
        return 1.0

    # Different dates: calculate parts
    total_days = 0.0

    # Start day contribution
    # Only count if weekday AND not holiday
    if start_date.weekday() < 5 and start_date.date() not in KR_HOLIDAYS:
        if start_time:  # 오전 or 오후 specified
            total_days += 0.5
        else:  # Full day
            total_days += 1.0

    # End day contribution
    # Only count if weekday AND not holiday
    if end_date.weekday() < 5 and end_date.date() not in KR_HOLIDAYS:
        if end_time:  # 오전 or 오후 specified
            total_days += 0.5
        else:  # Full day
            total_days += 1.0

    # Middle days (if any)
    if (end_date - start_date).days > 1:
        middle_start = start_date + timedelta(days=1)
        middle_end = end_date - timedelta(days=1)
        middle_business_days = calculate_business_days(middle_start, middle_end)
        total_days += middle_business_days

    return total_days


def parse_single_date_with_time_korean(text: str, current_date: datetime = None) -> tuple[datetime | None, str | None, str | None]:
    """
    Parse Korean date expressions with optional time indicator.

    Args:
        text: Korean date expression (e.g., "11월 4일 오전", "10월23일 오후", "오늘 오전")
        current_date: Reference date for relative expressions (default: today)

    Returns:
        Tuple of (parsed datetime object or None, time indicator ("오전"/"오후"/None), error message or None)
    """
    if current_date is None:
        current_date = datetime.now()

    text = text.strip()

    # Extract time indicator if present
    time_indicator = None
    if "오전" in text:
        time_indicator = "오전"
    elif "오후" in text:
        time_indicator = "오후"

    # Parse the date part using existing function
    parsed_date, error = parse_date_korean(text, current_date)

    return parsed_date, time_indicator, error


def parse_date_korean(text: str, current_date: datetime = None) -> tuple[datetime | None, str | None]:
    """
    Parse Korean date expressions to datetime object.

    Args:
        text: Korean date expression (e.g., "10월23일", "오늘", "10월 9일", "2026년 1월 6일")
        current_date: Reference date for relative expressions (default: today)

    Returns:
        Tuple of (parsed datetime object or None, error message or None)
    """
    if current_date is None:
        current_date = datetime.now()

    text = text.strip()

    # Handle relative dates
    if "오늘" in text:
        return current_date, None
    if "내일" in text:
        return current_date + timedelta(days=1), None

    # Handle day-of-week expressions (요일 파싱)
    weekday_map = {
        "월요일": 0, "화요일": 1, "수요일": 2, "목요일": 3,
        "금요일": 4, "토요일": 5, "일요일": 6
    }

    # Check for day-of-week pattern
    weekday_match = None
    target_weekday = None
    for day_name, day_num in weekday_map.items():
        if day_name in text:
            weekday_match = day_name
            target_weekday = day_num
            break

    if weekday_match is not None:
        current_weekday = current_date.weekday()

        # Determine if it's "이번주" or "차주/다음주"
        is_next_week = any(keyword in text for keyword in ["차주", "다음주", "다음 주"])
        is_this_week = any(keyword in text for keyword in ["이번주", "이번 주", "금주"])

        # Calculate the date
        # Days until target weekday from start of current week
        days_from_week_start = target_weekday - current_weekday

        if is_next_week:
            # Next week: add 7 days to this week's target day
            days_offset = days_from_week_start + 7
        elif is_this_week:
            # This week: use current week's target day
            days_offset = days_from_week_start
        else:
            # No week specifier: find the nearest future occurrence
            if days_from_week_start <= 0:
                # Already passed this week, go to next week
                days_offset = days_from_week_start + 7
            else:
                days_offset = days_from_week_start

        result_date = current_date + timedelta(days=days_offset)
        return result_date, None

    # Try parsing "YYYY년 M월 D일" format first (with explicit year)
    pattern_with_year = r'(\d{4})년\s*(\d{1,2})월\s*(\d{1,3})일'
    match = re.search(pattern_with_year, text)

    if match:
        year = int(match.group(1))
        month = int(match.group(2))
        day = int(match.group(3))

        # Validate ranges
        if month < 1 or month > 12:
            return None, f"월은 1~12 사이여야 합니다. 입력된 값: {month}월"
        if day < 1 or day > 31:
            return None, f"일은 1~31 사이여야 합니다. 입력된 값: {day}일"

        try:
            return datetime(year, month, day), None
        except ValueError as e:
            return None, f"유효하지 않은 날짜입니다: {year}년 {month}월 {day}일 (예: {month}월은 {day}일까지 없습니다)"

    # Try parsing "YY년 M월 D일" format (2-digit year)
    pattern_with_short_year = r'(\d{2})년\s*(\d{1,2})월\s*(\d{1,3})일'
    match = re.search(pattern_with_short_year, text)

    if match:
        year_short = int(match.group(1))
        month = int(match.group(2))
        day = int(match.group(3))

        # Convert 2-digit year to 4-digit year based on current century
        # Example: '19년' → 2019, '26년' → 2026, '99년' → 2099
        current_century = (current_date.year // 100) * 100
        year = current_century + year_short

        # Validate ranges
        if month < 1 or month > 12:
            return None, f"월은 1~12 사이여야 합니다. 입력된 값: {month}월"
        if day < 1 or day > 31:
            return None, f"일은 1~31 사이여야 합니다. 입력된 값: {day}일"

        try:
            return datetime(year, month, day), None
        except ValueError as e:
            return None, f"유효하지 않은 날짜입니다: {year}년 {month}월 {day}일 (예: {month}월은 {day}일까지 없습니다)"

    # Parse "X월 Y일" or "X월Y일" format (without year)
    pattern = r'(\d{1,2})월\s*(\d{1,3})일'
    match = re.search(pattern, text)

    if match:
        month = int(match.group(1))
        day = int(match.group(2))

        # Validate ranges
        if month < 1 or month > 12:
            return None, f"월은 1~12 사이여야 합니다. 입력된 값: {month}월"
        if day < 1 or day > 31:
            return None, f"일은 1~31 사이여야 합니다. 입력된 값: {day}일"

        # Determine year based on context
        # Vacation requests are typically for future dates
        year = current_date.year

        try:
            candidate_date = datetime(year, month, day)

            # If the date is in the past, assume next year
            if candidate_date < current_date.replace(hour=0, minute=0, second=0, microsecond=0):
                year += 1
                candidate_date = datetime(year, month, day)

            return candidate_date, None
        except ValueError as e:
            return None, f"유효하지 않은 날짜입니다: {year}년 {month}월 {day}일 (예: {month}월은 {day}일까지 없습니다)"

    return None, "날짜 형식을 인식할 수 없습니다. 예시: '10월 23일', '2026년 1월 6일', '오늘', '차주 수요일'"


def parse_date_range_korean(text: str, current_date: datetime = None) -> tuple[datetime | None, datetime | None, str | None, str | None, str | None]:
    """
    Parse Korean date range expressions to extract start and end dates with time indicators.

    Args:
        text: Korean text containing date range (e.g., "12월31일부터 1월 2일까지", "1월2일 오후부터 1월10일 오전까지")
        current_date: Reference date for year inference (default: today)

    Returns:
        Tuple of (start_date or None, end_date or None, start_time or None, end_time or None, error message or None)
        start_time/end_time can be "오전", "오후", or None (meaning full day)
    """
    if current_date is None:
        current_date = datetime.now()

    text = text.strip()

    # Pattern 1: "YYYY년 M월 D일부터 YYYY년 M월 D일까지" (with explicit years)
    # Capture optional time indicators like "오전", "오후" after the date
    pattern_with_years = r'(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일\s*(오전|오후)?\s*부터\s*(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일\s*(오전|오후)?\s*까지'
    match = re.search(pattern_with_years, text)

    if match:
        start_year = int(match.group(1))
        start_month = int(match.group(2))
        start_day = int(match.group(3))
        start_time = match.group(4)  # "오전", "오후", or None
        end_year = int(match.group(5))
        end_month = int(match.group(6))
        end_day = int(match.group(7))
        end_time = match.group(8)  # "오전", "오후", or None

        # Validate ranges
        if start_month < 1 or start_month > 12:
            return None, None, None, None, f"시작 월은 1~12 사이여야 합니다. 입력된 값: {start_month}월"
        if end_month < 1 or end_month > 12:
            return None, None, None, None, f"종료 월은 1~12 사이여야 합니다. 입력된 값: {end_month}월"
        if start_day < 1 or start_day > 31:
            return None, None, None, None, f"시작 일은 1~31 사이여야 합니다. 입력된 값: {start_day}일"
        if end_day < 1 or end_day > 31:
            return None, None, None, None, f"종료 일은 1~31 사이여야 합니다. 입력된 값: {end_day}일"

        try:
            start_date = datetime(start_year, start_month, start_day)
            end_date = datetime(end_year, end_month, end_day)

            # Sanity check: end_date should be after or equal to start_date
            if end_date < start_date:
                return None, None, None, None, f"종료일({end_year}년 {end_month}월 {end_day}일)이 시작일({start_year}년 {start_month}월 {start_day}일)보다 앞설 수 없습니다."

            return start_date, end_date, start_time, end_time, None

        except ValueError as e:
            return None, None, None, None, f"유효하지 않은 날짜 범위입니다: {start_year}년 {start_month}월 {start_day}일 ~ {end_year}년 {end_month}월 {end_day}일"

    # Pattern 2: "X월 Y일부터 M월 D일까지" (without years, infer from context)
    # Support formats: "12월31일부터 1월2일까지", "12월 31일부터 1월 2일까지"
    # Capture optional time indicators like "오전", "오후" after the date
    pattern_full = r'(\d{1,2})월\s*(\d{1,2})일\s*(오전|오후)?\s*부터\s*(\d{1,2})월\s*(\d{1,2})일\s*(오전|오후)?\s*까지'
    match = re.search(pattern_full, text)

    if match:
        start_month = int(match.group(1))
        start_day = int(match.group(2))
        start_time = match.group(3)  # "오전", "오후", or None
        end_month = int(match.group(4))
        end_day = int(match.group(5))
        end_time = match.group(6)  # "오전", "오후", or None

        # Validate ranges
        if start_month < 1 or start_month > 12:
            return None, None, None, None, f"시작 월은 1~12 사이여야 합니다. 입력된 값: {start_month}월"
        if end_month < 1 or end_month > 12:
            return None, None, None, None, f"종료 월은 1~12 사이여야 합니다. 입력된 값: {end_month}월"
        if start_day < 1 or start_day > 31:
            return None, None, None, None, f"시작 일은 1~31 사이여야 합니다. 입력된 값: {start_day}일"
        if end_day < 1 or end_day > 31:
            return None, None, None, None, f"종료 일은 1~31 사이여야 합니다. 입력된 값: {end_day}일"

        # Determine year for start date
        start_year = current_date.year

        try:
            start_date = datetime(start_year, start_month, start_day)

            # If start date is in the past, assume next year
            if start_date < current_date.replace(hour=0, minute=0, second=0, microsecond=0):
                start_year += 1
                start_date = datetime(start_year, start_month, start_day)

            # Determine year for end date
            # If end month < start month, it's next year (e.g., 12/31 -> 1/2)
            end_year = start_year
            if end_month < start_month:
                end_year += 1

            end_date = datetime(end_year, end_month, end_day)

            # Sanity check: end_date should be after start_date
            if end_date < start_date:
                return None, None, None, None, f"종료일({end_year}년 {end_month}월 {end_day}일)이 시작일({start_year}년 {start_month}월 {start_day}일)보다 앞설 수 없습니다."

            return start_date, end_date, start_time, end_time, None

        except ValueError as e:
            return None, None, None, None, f"유효하지 않은 날짜 범위입니다: {start_year}년 {start_month}월 {start_day}일 ~ {end_year}년 {end_month}월 {end_day}일"

    # No date range found
    return None, None, None, None, None


def parse_duration_korean(text: str) -> float | None:
    """
    Parse Korean duration expressions to number of days.

    Args:
        text: Korean duration expression (e.g., "하루", "1일", "2일", "오후", "반차")

    Returns:
        Number of days as float or None if parsing fails
    """
    text = text.strip().lower()

    # Skip duration parsing if this is a date range pattern ("부터...까지")
    # Process explicit numeric durations first (higher priority)
    if "부터" in text and "까지" in text:
        # This is a date range, not a duration expression
        # Look for explicit duration after the date range
        # Pattern: "X월 Y일부터 M월 D일까지 Z일"
        after_date_pattern = r'까지.*?(\d+(?:\.\d+)?)\s*일(?:\s|$|휴가|신청|연차)'
        match = re.search(after_date_pattern, text)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                pass
        return None  # No explicit duration found in date range

    # "하루" = 1 day (check early to avoid confusion with date patterns)
    if "하루" in text:
        return 1.0

    # Handle "X일부터 Y일" pattern - extract Y after "부터"
    if "부터" in text:
        # Get the part after "부터"
        parts = text.split("부터")
        if len(parts) > 1:
            after_from = parts[-1]
            pattern = r'(\d+(?:\.\d+)?)\s*일(?:\s|$|휴가|신청|연차)'
            match = re.search(pattern, after_from)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    pass

    # IMPORTANT: Check for half-day expressions BEFORE numeric patterns
    # This prevents "11월 4일 오전 반차" from being parsed as "4일"
    if any(word in text for word in ["오전", "오후", "반차"]):
        return 0.5

    # Extract number + "일" pattern with context (find all and use the last one)
    # Only match if followed by space, end of string, or keywords like "휴가", "연차"
    # BUT: Exclude if preceded by month pattern "X월" to avoid matching dates
    pattern = r'(?<![월\d])\s*(\d+(?:\.\d+)?)\s*일(?:\s|$|휴가|신청|연차|간)'
    matches = list(re.finditer(pattern, text))

    if matches:
        # Use the last match to avoid date confusion
        last_match = matches[-1]
        try:
            return float(last_match.group(1))
        except ValueError:
            pass  # Continue to try other patterns

    return None


def parse_reason_korean(text: str) -> str:
    """
    Parse Korean reason expressions from vacation request text.

    Args:
        text: Korean vacation request text

    Returns:
        Reason string (default: "개인 사유")
    """
    text = text.strip()

    # Pattern priority (more specific patterns first)
    patterns = [
        # Pattern 1: "이유는 X" / "이유: X" (with colon or 는/은)
        r'이유\s*(?:는|은|:|：)\s*([가-힣\s]+?)(?:\s*(?:이야|야|입니다|임|이네요|네요|이에요|에요)|$|\.)',

        # Pattern 2: "사유는 X" / "사유: X" (with colon or 는/은)
        r'사유\s*(?:는|은|:|：)\s*([가-힣\s]+?)(?:\s*(?:이야|야|입니다|임|이네요|네요|이에요|에요)|$|\.)',

        # Pattern 3: "X (사유|이유)로" - Captures only the noun before 사유/이유
        # Uses word boundary to avoid capturing preceding context
        # Matches patterns like "개인 사유로", "가족 여행 이유로"
        r'(?:^|[,.\s])\s*([가-힣]+(?:\s+[가-힣]+)?\s+(?:사유|이유))\s*로',

        # Pattern 4: "X 때문에"
        r'([가-힣\s]+?)\s*때문에',
    ]

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            reason = match.group(1).strip()

            # Clean up trailing particles and whitespace
            reason = re.sub(r'[.\s]+$', '', reason)

            # For pattern 3: if reason ends with "사유" or "이유", keep it (it's part of the phrase)
            # No special handling needed - "개인 사유", "가족 여행" etc are valid as-is

            # Validate: should not contain certain keywords that indicate it's not a reason
            invalid_keywords = ['휴가', '신청서', '작성', '해줘', '해주세요', '부탁', '요청']
            if reason and not any(keyword in reason for keyword in invalid_keywords):
                return reason

    # Default reason if not found
    return "개인 사유"


mcp = FastMCP("mcp-vaction")


@mcp.tool()
def calculate_total_vacation_days() -> str:
    """Calculate total vacation days from all vacation request documents in test_data folder"""
    try:
        # Check if directory exists
        if not OUTPUT_DIR.exists():
            return f"Error: vacation directory not found at {OUTPUT_DIR}"

        # Get all vacation requests
        requests = get_vacation_requests(OUTPUT_DIR)

        if not requests:
            return "No vacation request files found in test_data folder"

        # Calculate total days
        total_days = calculate_total_days(requests)

        # Build detailed response
        response_lines = [
            "휴가 신청서 분석 결과",
            "=" * 50,
            ""
        ]

        # Add individual requests
        for request in sorted(requests, key=lambda r: r.date):
            date_str = request.date.strftime('%Y년 %m월 %d일')
            response_lines.append(
                f"- {date_str}: {request.days}일 ({request.name})"
            )

        response_lines.extend([
            "",
            "=" * 50,
            f"총 휴가 사용 일수: {total_days}일",
            f"총 파일 개수: {len(requests)}개"
        ])

        return "\n".join(response_lines)

    except Exception as e:
        return f"Error processing vacation requests: {str(e)}"


@mcp.tool()
def create_vacation_request(request_text: str) -> str:
    """
    Create a vacation request document based on natural language input.

    Args:
        request_text: Natural language request in Korean
                     Examples:
                     - "10월23일 하루 휴가 신청서 작성해줘"
                     - "오늘 오후 휴가 신청서 작성해줘"
                     - "10월 9일부터 2일 휴가 신청서 작성해줘"

    Returns:
        Details about the created vacation request document
    """
    try:
        # Parse duration and reason
        duration = parse_duration_korean(request_text)
        reason = parse_reason_korean(request_text)

        # Try to parse date range first (e.g., "12월31일부터 1월 2일까지", "1월2일 오후부터 1월10일 오전까지")
        start_date, end_date, start_time, end_time, range_error = parse_date_range_korean(request_text)

        # If date range found, use those dates
        if start_date is not None and end_date is not None:
            vacation_date = start_date  # Use start_date as the primary date for filename
        else:
            # No date range, try single date parsing with time indicator
            vacation_date, single_time_indicator, date_error = parse_single_date_with_time_korean(request_text)

            if vacation_date is None:
                # Return the specific error message from parsing
                error_msg = date_error if date_error else "날짜를 파싱할 수 없습니다."
                return f"[날짜 입력 오류]\n\n{error_msg}\n\n올바른 날짜 형식으로 다시 입력해주세요.\n예시: '10월 23일 하루 휴가', '2026년 1월 6일 하루 휴가', '12월31일부터 1월 2일까지'"

            # Single date: calculate end_date based on duration
            start_date = vacation_date

            # If we have a time indicator from single date parsing, use it
            if single_time_indicator and not start_time:
                start_time = single_time_indicator

            if duration is not None:
                # For half-day, end_date is same as start_date
                if duration == 0.5:
                    end_date = start_date
                    # For single date half-day, only set start_time (end_time remains None)
                    # This way calculate_business_days_with_half_day will correctly return 0.5
                else:
                    # For full days, calculate end_date by adding business days
                    # We need to find the date that is 'duration' business days away
                    end_date = start_date
                    remaining_days = int(duration)

                    # If duration is 1, end_date should be same as start_date
                    if remaining_days > 1:
                        days_counted = 1  # Start date counts as 1 business day
                        current = start_date + timedelta(days=1)

                        while days_counted < remaining_days:
                            # Only count weekdays
                            if current.weekday() < 5:
                                days_counted += 1
                            if days_counted < remaining_days:
                                current += timedelta(days=1)

                        end_date = current
            else:
                # No duration specified with single date
                return f"[기간 입력 오류]\n\n기간을 파싱할 수 없습니다: {request_text}\n\n올바른 기간 형식으로 다시 입력해주세요.\n예시: '하루', '1일', '2일', '오후', '반차'"

        # Calculate actual business days from date range if available
        calculated_duration = None
        duration_warning = None

        if start_date is not None and end_date is not None:
            # Always calculate the actual business days from date range
            calculated_duration = calculate_business_days_with_half_day(start_date, end_date, start_time, end_time)

            # If user provided explicit duration, check for mismatch
            if duration is not None and duration != calculated_duration:
                duration_warning = (
                    f"\n⚠️  입력된 기간({duration}일)과 실제 근무일({calculated_duration}일)이 다릅니다.\n"
                    f"    날짜 범위: {start_date.strftime('%Y년 %m월 %d일')} ~ {end_date.strftime('%Y년 %m월 %d일')}\n"
                    f"    → 실제 근무일({calculated_duration}일)로 계산합니다.\n"
                )

            # Use calculated duration from date range
            duration = calculated_duration

        # Validate we have duration
        if duration is None:
            return f"[기간 입력 오류]\n\n기간을 파싱할 수 없습니다: {request_text}\n\n올바른 기간 형식으로 다시 입력해주세요.\n예시: '하루', '1일', '2일', '오후', '반차'"

        # Check if template exists
        if not TEMPLATE_PATH.exists():
            return f"템플릿 파일을 찾을 수 없습니다: {TEMPLATE_PATH}\n\n환경 변수 VACATION_TEMPLATE_PATH를 설정하거나, test_data 폴더에 템플릿을 배치해주세요."

        # Extract name from template filename
        name = extract_name_from_template(TEMPLATE_PATH)
        if name is None:
            return f"[템플릿 파일명 오류]\n\n템플릿 파일명에서 이름을 추출할 수 없습니다: {TEMPLATE_PATH.name}\n\n올바른 형식: _휴가신청서_{{이름}}.docx\n예시: _휴가신청서_홍길동.docx"

        # Generate filename
        date_str = vacation_date.strftime('%Y%m%d')
        filename = f"{date_str}_{duration}일_휴가신청서_{name}.docx"
        output_path = OUTPUT_DIR / filename

        # Copy template file
        shutil.copy2(TEMPLATE_PATH, output_path)

        # Open and modify the document
        doc = Document(str(output_path))

        # Format dates for display (including half-day indicators)
        start_date_str = start_date.strftime('%Y년 %m월 %d일')
        if start_time:
            start_date_str += f" {start_time}"

        end_date_str = end_date.strftime('%Y년 %m월 %d일')
        if end_time:
            end_date_str += f" {end_time}"

        # Format dates for the form (with underscores removed)
        start_year = start_date.strftime('%Y')
        start_month = start_date.strftime('%m').lstrip('0')
        start_day = start_date.strftime('%d').lstrip('0')

        end_year = end_date.strftime('%Y')
        end_month = end_date.strftime('%m').lstrip('0')
        end_day = end_date.strftime('%d').lstrip('0')

        # Replace date fields in tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    # Replace date period field (기간)
                    if '202_ 년 ___월 ___일' in cell.text or '202__ 년 ___월 ___일' in cell.text:
                        # Check if this is a half-day request (same start/end date with only one time indicator)
                        is_half_day = (
                            start_date == end_date and
                            duration == 0.5 and
                            (start_time or end_time) and
                            not (start_time and end_time)
                        )

                        if is_half_day:
                            # For half-day: just show "YYYY년 MM월 DD일 오전/오후"
                            time_indicator = start_time or end_time
                            new_text = f"{start_year}년 {start_month}월 {start_day}일 {time_indicator}"
                        else:
                            # For multi-day or full-day: show range "start ~ end 까지"
                            start_text = f"{start_year}년 {start_month}월 {start_day}일"
                            if start_time:
                                start_text += f" {start_time}"

                            end_text = f"{end_year}년 {end_month}월 {end_day}일"
                            if end_time:
                                end_text += f" {end_time}"

                            new_text = f"{start_text} ~\n{end_text} 까지"

                        cell.text = new_text

                    # Replace duration field (일간)
                    if '일간' in cell.text and cell.text.strip().endswith('일간'):
                        cell.text = f"      {duration}일간"

        # Fill in reason field in Table 1, Row 4, Cell 1
        if len(doc.tables) > 1:
            vacation_table = doc.tables[1]  # Table 1 is the vacation info table
            if len(vacation_table.rows) > 4:
                reason_row = vacation_table.rows[4]  # Row 4 is the reason row
                if len(reason_row.cells) > 1:
                    reason_row.cells[1].text = reason

        # Save the modified document
        doc.save(str(output_path))

        # Build response
        response_lines = [
            "휴가 신청서 생성 완료",
            "=" * 50,
        ]

        # Add warning if there was a duration mismatch
        if duration_warning:
            response_lines.append(duration_warning)

        response_lines.extend([
            "",
            f"파일명: {filename}",
            f"저장 위치: {output_path}",
            "",
            "파싱 정보:",
            f"  - 시작일: {start_date_str}",
            f"  - 종료일: {end_date_str}",
            f"  - 기간: {duration}일 (주말 제외 근무일 기준)",
            f"  - 신청자: {name}",
            f"  - 신청 사유: {reason}",
            "",
            "=" * 50,
        ])

        return "\n".join(response_lines)

    except Exception as e:
        return f"휴가 신청서 생성 중 오류 발생: {str(e)}"


def main():
    """Main entry point."""
    mcp.run()


if __name__ == "__main__":
    main()
