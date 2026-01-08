"""Unit tests for parsing functions in mcp_vaction."""

import pytest
from datetime import datetime
from pathlib import Path

from mcp_vaction.server import (
    parse_date_korean,
    parse_single_date_with_time_korean,
    parse_date_range_korean,
    parse_duration_korean,
    parse_reason_korean,
    extract_name_from_template,
    calculate_business_days,
    calculate_business_days_with_half_day,
)
from mcp_vaction.parser import (
    parse_vacation_filename,
    calculate_total_days,
    VacationRequest,
)


class TestParseDateKorean:
    """Tests for parse_date_korean function."""

    def test_four_digit_year(self):
        """Test parsing dates with 4-digit year."""
        current_date = datetime(2025, 10, 23)

        result, error = parse_date_korean("2026년 10월 23일", current_date)
        assert result == datetime(2026, 10, 23)
        assert error is None

        result, error = parse_date_korean("2025년 1월 6일", current_date)
        assert result == datetime(2025, 1, 6)
        assert error is None

    def test_two_digit_year(self):
        """Test parsing dates with 2-digit year (current century)."""
        current_date = datetime(2025, 10, 23)

        # '26년' should become 2026
        result, error = parse_date_korean("26년10월23일", current_date)
        assert result == datetime(2026, 10, 23)
        assert error is None

        # '19년' should become 2019
        result, error = parse_date_korean("19년1월1일", current_date)
        assert result == datetime(2019, 1, 1)
        assert error is None

        # '99년' should become 2099
        result, error = parse_date_korean("99년12월31일", current_date)
        assert result == datetime(2099, 12, 31)
        assert error is None

    def test_no_year(self):
        """Test parsing dates without year (infer from context)."""
        current_date = datetime(2025, 10, 23)

        # Same date (today)
        result, error = parse_date_korean("10월 23일", current_date)
        assert result == datetime(2025, 10, 23)
        assert error is None

        # Future date in same year
        result, error = parse_date_korean("12월 25일", current_date)
        assert result == datetime(2025, 12, 25)
        assert error is None

        # Past date -> next year
        result, error = parse_date_korean("1월 6일", current_date)
        assert result == datetime(2026, 1, 6)
        assert error is None

    def test_relative_dates(self):
        """Test parsing relative date expressions."""
        current_date = datetime(2025, 10, 23)

        result, error = parse_date_korean("오늘", current_date)
        assert result == datetime(2025, 10, 23)
        assert error is None

        result, error = parse_date_korean("내일", current_date)
        assert result == datetime(2025, 10, 24)
        assert error is None

    def test_invalid_month(self):
        """Test handling invalid month values."""
        current_date = datetime(2025, 10, 23)

        result, error = parse_date_korean("2026년 13월 1일", current_date)
        assert result is None
        assert "월은 1~12 사이여야 합니다" in error

        result, error = parse_date_korean("2026년 0월 1일", current_date)
        assert result is None
        assert "월은 1~12 사이여야 합니다" in error

    def test_invalid_day(self):
        """Test handling invalid day values."""
        current_date = datetime(2025, 10, 23)

        result, error = parse_date_korean("2026년 1월 50일", current_date)
        assert result is None
        assert "일은 1~31 사이여야 합니다" in error

        result, error = parse_date_korean("10월 101일", current_date)
        assert result is None
        assert "일은 1~31 사이여야 합니다" in error

    def test_invalid_date_combination(self):
        """Test handling dates that don't exist (e.g., Feb 30)."""
        current_date = datetime(2025, 10, 23)

        result, error = parse_date_korean("2026년 2월 30일", current_date)
        assert result is None
        assert "유효하지 않은 날짜입니다" in error

    def test_unparseable_text(self):
        """Test handling unparseable text."""
        current_date = datetime(2025, 10, 23)

        result, error = parse_date_korean("random text", current_date)
        assert result is None
        assert "날짜 형식을 인식할 수 없습니다" in error

    def test_next_week_weekday(self):
        """Test parsing '차주 수요일' (next week Wednesday)."""
        # 2026-01-08 is Thursday (weekday=3)
        current_date = datetime(2026, 1, 8)

        # 차주 수요일 = 2026-01-14 (Wednesday of next week)
        result, error = parse_date_korean("차주 수요일", current_date)
        assert result == datetime(2026, 1, 14)
        assert error is None

        # 다음주 월요일 = 2026-01-12
        result, error = parse_date_korean("다음주 월요일", current_date)
        assert result == datetime(2026, 1, 12)
        assert error is None

        # 다음 주 금요일 = 2026-01-16
        result, error = parse_date_korean("다음 주 금요일", current_date)
        assert result == datetime(2026, 1, 16)
        assert error is None

    def test_this_week_weekday(self):
        """Test parsing '이번주 금요일' (this week Friday)."""
        # 2026-01-08 is Thursday (weekday=3)
        current_date = datetime(2026, 1, 8)

        # 이번주 금요일 = 2026-01-09
        result, error = parse_date_korean("이번주 금요일", current_date)
        assert result == datetime(2026, 1, 9)
        assert error is None

        # 이번 주 월요일 = 2026-01-05 (already passed, but "이번주" explicitly means this week)
        result, error = parse_date_korean("이번 주 월요일", current_date)
        assert result == datetime(2026, 1, 5)
        assert error is None

        # 금주 수요일 = 2026-01-07 (already passed)
        result, error = parse_date_korean("금주 수요일", current_date)
        assert result == datetime(2026, 1, 7)
        assert error is None

    def test_weekday_without_week_specifier(self):
        """Test parsing weekday without week specifier (nearest future)."""
        # 2026-01-08 is Thursday (weekday=3)
        current_date = datetime(2026, 1, 8)

        # 금요일 (no specifier) = 2026-01-09 (nearest future Friday)
        result, error = parse_date_korean("금요일", current_date)
        assert result == datetime(2026, 1, 9)
        assert error is None

        # 수요일 (no specifier) = 2026-01-14 (next Wednesday, since this week's passed)
        result, error = parse_date_korean("수요일", current_date)
        assert result == datetime(2026, 1, 14)
        assert error is None

        # 목요일 (today) = 2026-01-15 (next week, since today doesn't count as future)
        result, error = parse_date_korean("목요일", current_date)
        assert result == datetime(2026, 1, 15)
        assert error is None


class TestParseDateRangeKorean:
    """Tests for parse_date_range_korean function."""

    def test_basic_date_range(self):
        """Test parsing basic date range within same year."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("10월 9일부터 10월 10일까지", current_date)
        assert start == datetime(2026, 10, 9)
        assert end == datetime(2026, 10, 10)
        assert start_time is None
        assert end_time is None
        assert error is None

    def test_cross_year_date_range(self):
        """Test parsing date range that crosses year boundary."""
        current_date = datetime(2025, 10, 23)

        # December to January
        start, end, start_time, end_time, error = parse_date_range_korean("12월31일부터 1월 2일까지", current_date)
        assert start == datetime(2025, 12, 31)
        assert end == datetime(2026, 1, 2)
        assert start_time is None
        assert end_time is None
        assert error is None

    def test_same_month_date_range(self):
        """Test parsing date range within same month."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("12월 25일부터 12월 27일까지", current_date)
        assert start == datetime(2025, 12, 25)
        assert end == datetime(2025, 12, 27)
        assert start_time is None
        assert end_time is None
        assert error is None

    def test_date_range_with_spaces(self):
        """Test parsing date range with various spacing."""
        current_date = datetime(2025, 10, 23)

        # With spaces
        start, end, start_time, end_time, error = parse_date_range_korean("10월 9일 부터 10월 10일 까지", current_date)
        assert start == datetime(2026, 10, 9)
        assert end == datetime(2026, 10, 10)
        assert start_time is None
        assert end_time is None
        assert error is None

    def test_invalid_start_month(self):
        """Test handling invalid start month."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("13월 1일부터 1월 2일까지", current_date)
        assert start is None
        assert end is None
        assert start_time is None
        assert end_time is None
        assert "시작 월은 1~12 사이여야 합니다" in error

    def test_invalid_end_day(self):
        """Test handling invalid end day."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("12월 1일부터 1월 50일까지", current_date)
        assert start is None
        assert end is None
        assert start_time is None
        assert end_time is None
        assert "종료 일은 1~31 사이여야 합니다" in error

    def test_invalid_date_in_range(self):
        """Test handling date range with invalid date (e.g., Feb 30)."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("2월 1일부터 2월 30일까지", current_date)
        assert start is None
        assert end is None
        assert start_time is None
        assert end_time is None
        assert "유효하지 않은 날짜 범위입니다" in error

    def test_no_date_range(self):
        """Test handling text without date range."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("10월 23일 하루 휴가", current_date)
        assert start is None
        assert end is None
        assert start_time is None
        assert end_time is None
        assert error is None  # No error, just not a date range

    def test_past_date_range(self):
        """Test that past date ranges are moved to next year."""
        current_date = datetime(2025, 10, 23)

        # 10월 9일 is in the past -> should be 2026
        start, end, start_time, end_time, error = parse_date_range_korean("10월 9일부터 10월 11일까지", current_date)
        assert start == datetime(2026, 10, 9)
        assert end == datetime(2026, 10, 11)
        assert start_time is None
        assert end_time is None
        assert error is None

    def test_date_range_with_explicit_years_same_year(self):
        """Test parsing date range with explicit years in same year."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("2025년 5월 31일부터 2025년 6월 2일까지", current_date)
        assert start == datetime(2025, 5, 31)
        assert end == datetime(2025, 6, 2)
        assert start_time is None
        assert end_time is None
        assert error is None

    def test_date_range_with_explicit_years_different_years(self):
        """Test parsing date range with explicit years across different years."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("2025년 12월 31일부터 2026년 1월 2일까지", current_date)
        assert start == datetime(2025, 12, 31)
        assert end == datetime(2026, 1, 2)
        assert start_time is None
        assert end_time is None
        assert error is None

    def test_date_range_with_explicit_years_no_spaces(self):
        """Test parsing date range with explicit years and no spaces."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("2025년5월31일부터2025년6월2일까지", current_date)
        assert start == datetime(2025, 5, 31)
        assert end == datetime(2025, 6, 2)
        assert start_time is None
        assert end_time is None
        assert error is None

    def test_date_range_with_explicit_years_invalid_range(self):
        """Test parsing date range with explicit years where end is before start."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("2025년 6월 2일부터 2025년 5월 31일까지", current_date)
        assert start is None
        assert end is None
        assert start_time is None
        assert end_time is None
        assert "종료일" in error and "시작일" in error and "앞설 수 없습니다" in error


class TestParseDurationKorean:
    """Tests for parse_duration_korean function."""

    def test_haru(self):
        """Test parsing '하루' (one day)."""
        assert parse_duration_korean("하루") == 1.0
        assert parse_duration_korean("하루 휴가") == 1.0

    def test_half_day(self):
        """Test parsing half-day expressions."""
        assert parse_duration_korean("오전") == 0.5
        assert parse_duration_korean("오후") == 0.5
        assert parse_duration_korean("반차") == 0.5
        assert parse_duration_korean("오전 휴가") == 0.5

    def test_numeric_days(self):
        """Test parsing numeric day expressions."""
        assert parse_duration_korean("1일") == 1.0
        assert parse_duration_korean("2일") == 2.0
        assert parse_duration_korean("1.5일") == 1.5
        assert parse_duration_korean("0.5일") == 0.5

    def test_complex_patterns(self):
        """Test parsing complex patterns with dates and days."""
        # Should extract the duration after '부터'
        assert parse_duration_korean("10월 9일부터 2일") == 2.0

        # Should use the last number to avoid date confusion
        assert parse_duration_korean("10월 23일 하루 휴가") == 1.0

    def test_invalid_duration(self):
        """Test handling unparseable duration."""
        assert parse_duration_korean("알 수 없음") is None
        assert parse_duration_korean("") is None

    def test_date_range_with_duration(self):
        """Test parsing duration from date range with explicit duration."""
        # Date range with explicit duration should extract the duration
        assert parse_duration_korean("12월31일부터 1월 2일까지 2일 휴가") == 2.0
        assert parse_duration_korean("10월 9일부터 10월 10일까지 1.5일") == 1.5

    def test_date_range_without_duration(self):
        """Test that date range without explicit duration returns None."""
        # Date range without explicit duration should return None
        # (duration will be calculated from date difference instead)
        assert parse_duration_korean("12월31일부터 1월 2일까지") is None
        assert parse_duration_korean("10월 9일부터 10월 11일까지 휴가") is None

    def test_date_range_with_years_and_explicit_duration(self):
        """Test parsing duration from date range with explicit years and duration."""
        # Date range with years and explicit duration should extract the duration
        assert parse_duration_korean("2025년 5월31일부터 2025년 6월2일까지 1.5일") == 1.5
        assert parse_duration_korean("2025년 12월31일부터 2026년 1월 2일까지 2일 휴가") == 2.0

    def test_date_range_with_years_without_duration(self):
        """Test that date range with years but without explicit duration returns None."""
        # Date range with years but no explicit duration should return None
        assert parse_duration_korean("2025년 5월31일부터 2025년 6월2일까지") is None
        assert parse_duration_korean("2025년 12월31일부터 2026년 1월 2일까지 휴가") is None


class TestParseReasonKorean:
    """Tests for parse_reason_korean function."""

    def test_reason_with_iyuneun(self):
        """Test parsing '이유는 X' pattern."""
        assert parse_reason_korean("이유는 가족 여행이야") == "가족 여행"
        assert parse_reason_korean("이유는 가족 여행") == "가족 여행"
        assert parse_reason_korean("이유: 가족 여행") == "가족 여행"

    def test_reason_with_sayuneun(self):
        """Test parsing '사유는 X' pattern."""
        assert parse_reason_korean("사유는 병원 진료입니다") == "병원 진료"
        assert parse_reason_korean("사유: 개인 용무") == "개인 용무"

    def test_reason_with_sayuro_pattern(self):
        """Test parsing 'X 사유로' pattern."""
        # "개인 사유"는 관용구로 그대로 유지
        assert parse_reason_korean("개인 사유로 휴가 신청서 작성해줘") == "개인 사유"
        # 다른 경우 "사유"/"이유"가 포함될 수 있음
        result = parse_reason_korean("가족 여행 사유로 휴가 신청합니다")
        assert result in ["가족 여행", "가족 여행 사유"]  # Both acceptable
        result = parse_reason_korean("병원 진료 이유로 연차 사용")
        assert result in ["병원 진료", "병원 진료 이유"]  # Both acceptable

    def test_default_reason(self):
        """Test default reason when not found."""
        assert parse_reason_korean("하루 휴가") == "개인 사유"
        assert parse_reason_korean("10월 23일") == "개인 사유"
        assert parse_reason_korean("") == "개인 사유"

    def test_cleanup_particles(self):
        """Test cleanup of trailing particles."""
        assert parse_reason_korean("이유는 가족 여행이야") == "가족 여행"
        assert parse_reason_korean("사유는 병원 진료입니다") == "병원 진료"

    def test_invalid_reason_filtering(self):
        """Test that invalid reasons (containing keywords) are filtered out."""
        # These should fall back to default
        assert parse_reason_korean("휴가 신청서로 작성해줘") == "개인 사유"
        assert parse_reason_korean("작성 요청") == "개인 사유"

    def test_reason_without_prefix_words(self):
        """Test that preceding words like '일간' are not included in reason."""
        # Should extract only "개인 사유", not "일간 개인 사유"
        assert parse_reason_korean("2일간 개인 사유로 휴가") == "개인 사유"
        assert parse_reason_korean("3일간 가족 여행 사유로") == "가족 여행 사유"


class TestParseVacationFilename:
    """Tests for parse_vacation_filename function."""

    def test_valid_filename(self):
        """Test parsing valid vacation request filenames."""
        result = parse_vacation_filename("20250106_1.5일_휴가신청서_홍길동.docx")

        assert result is not None
        assert result.date == datetime(2025, 1, 6)
        assert result.days == 1.5
        assert result.name == "홍길동"
        assert result.filename == "20250106_1.5일_휴가신청서_홍길동.docx"

    def test_integer_days(self):
        """Test parsing filenames with integer days."""
        result = parse_vacation_filename("20251225_1일_휴가신청서_홍길동.docx")

        assert result is not None
        assert result.days == 1.0

    def test_half_day(self):
        """Test parsing filenames with half day."""
        result = parse_vacation_filename("20251208_0.5일_휴가신청서_홍길동.docx")

        assert result is not None
        assert result.days == 0.5

    def test_invalid_filename(self):
        """Test handling invalid filenames."""
        assert parse_vacation_filename("invalid.docx") is None
        assert parse_vacation_filename("20250106_휴가신청서.docx") is None
        assert parse_vacation_filename("_휴가신청서_홍길동.docx") is None

    def test_invalid_date(self):
        """Test handling filenames with invalid dates."""
        assert parse_vacation_filename("20251340_1일_휴가신청서_홍길동.docx") is None


class TestCalculateTotalDays:
    """Tests for calculate_total_days function."""

    def test_single_request(self):
        """Test calculating total with single request."""
        requests = [
            VacationRequest(
                date=datetime(2025, 1, 6),
                days=1.5,
                name="홍길동",
                filename="test.docx"
            )
        ]
        assert calculate_total_days(requests) == 1.5

    def test_multiple_requests(self):
        """Test calculating total with multiple requests."""
        requests = [
            VacationRequest(datetime(2025, 1, 6), 1.5, "홍길동", "test1.docx"),
            VacationRequest(datetime(2025, 2, 17), 0.5, "홍길동", "test2.docx"),
            VacationRequest(datetime(2025, 4, 7), 1.0, "홍길동", "test3.docx"),
        ]
        assert calculate_total_days(requests) == 3.0

    def test_empty_list(self):
        """Test calculating total with empty list."""
        assert calculate_total_days([]) == 0.0


class TestExtractNameFromTemplate:
    """Tests for extract_name_from_template function."""

    def test_valid_template_filename(self):
        """Test extracting name from valid template filename."""
        # Korean name
        template_path = Path("_휴가신청서_홍길동.docx")
        assert extract_name_from_template(template_path) == "홍길동"

        # Different Korean name
        template_path = Path("_휴가신청서_홍길동.docx")
        assert extract_name_from_template(template_path) == "홍길동"

        # Another Korean name
        template_path = Path("_휴가신청서_김철수.docx")
        assert extract_name_from_template(template_path) == "김철수"

    def test_name_with_spaces(self):
        """Test extracting name with spaces (if any)."""
        template_path = Path("_휴가신청서_John Doe.docx")
        assert extract_name_from_template(template_path) == "John Doe"

    def test_name_with_mixed_characters(self):
        """Test extracting name with mixed Korean and English."""
        template_path = Path("_휴가신청서_김철수Kim.docx")
        assert extract_name_from_template(template_path) == "김철수Kim"

    def test_invalid_filename_format(self):
        """Test with invalid filename formats."""
        # Missing prefix
        template_path = Path("휴가신청서_홍길동.docx")
        assert extract_name_from_template(template_path) is None

        # Wrong prefix
        template_path = Path("_연차신청서_홍길동.docx")
        assert extract_name_from_template(template_path) is None

        # Missing extension
        template_path = Path("_휴가신청서_홍길동")
        assert extract_name_from_template(template_path) is None

        # Wrong extension
        template_path = Path("_휴가신청서_홍길동.doc")
        assert extract_name_from_template(template_path) is None

    def test_empty_name(self):
        """Test with empty name in filename."""
        # Name cannot be empty due to .+ in regex (requires at least 1 character)
        template_path = Path("_휴가신청서_.docx")
        # Should return None since name is required
        assert extract_name_from_template(template_path) is None

    def test_with_full_path(self):
        """Test extraction works with full path."""
        template_path = Path("/Users/test/Projects/test_data/_휴가신청서_홍길동.docx")
        assert extract_name_from_template(template_path) == "홍길동"


class TestParseDateRangeWithHalfDay:
    """Tests for parse_date_range_korean with half-day (오전/오후) support."""

    def test_afternoon_to_morning(self):
        """Test parsing '오후부터 오전까지' pattern."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("1월 2일 오후부터 1월 10일 오전까지", current_date)
        assert start == datetime(2026, 1, 2)
        assert end == datetime(2026, 1, 10)
        assert start_time == "오후"
        assert end_time == "오전"
        assert error is None

    def test_afternoon_to_full_day(self):
        """Test parsing '오후부터 (full day)까지' pattern."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("1월 3일 오후부터 1월 5일까지", current_date)
        assert start == datetime(2026, 1, 3)
        assert end == datetime(2026, 1, 5)
        assert start_time == "오후"
        assert end_time is None
        assert error is None

    def test_full_day_to_morning(self):
        """Test parsing '(full day)부터 오전까지' pattern."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("1월 6일부터 1월 10일 오전까지", current_date)
        assert start == datetime(2026, 1, 6)
        assert end == datetime(2026, 1, 10)
        assert start_time is None
        assert end_time == "오전"
        assert error is None

    def test_morning_to_afternoon(self):
        """Test parsing '오전부터 오후까지' pattern."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("1월 2일 오전부터 1월 10일 오후까지", current_date)
        assert start == datetime(2026, 1, 2)
        assert end == datetime(2026, 1, 10)
        assert start_time == "오전"
        assert end_time == "오후"
        assert error is None

    def test_same_day_afternoon_only(self):
        """Test parsing same day with 오후 only."""
        current_date = datetime(2025, 10, 23)

        start, end, start_time, end_time, error = parse_date_range_korean("1월 2일 오후부터 1월 2일까지", current_date)
        assert start == datetime(2026, 1, 2)
        assert end == datetime(2026, 1, 2)
        assert start_time == "오후"
        assert end_time is None
        assert error is None


class TestCalculateBusinessDaysWithHalfDay:
    """Tests for calculate_business_days_with_half_day function."""

    def test_same_day_afternoon_only(self):
        """Test same day with 오후 only."""
        # Thursday (Jan 2, 2025) 오후
        result = calculate_business_days_with_half_day(
            datetime(2025, 1, 2), datetime(2025, 1, 2), "오후", None
        )
        assert result == 0.5

    def test_same_day_morning_only(self):
        """Test same day with 오전 only."""
        # Thursday (Jan 2, 2025) 오전
        result = calculate_business_days_with_half_day(
            datetime(2025, 1, 2), datetime(2025, 1, 2), "오전", None
        )
        assert result == 0.5

    def test_same_day_both_half_days(self):
        """Test same day with both 오전 and 오후 (should be full day)."""
        # Thursday (Jan 2, 2025) 오전부터 오후까지 = full day
        result = calculate_business_days_with_half_day(
            datetime(2025, 1, 2), datetime(2025, 1, 2), "오전", "오후"
        )
        assert result == 1.0

    def test_same_day_no_time_weekday(self):
        """Test same day with no time indicator on weekday."""
        # Thursday (Jan 2, 2025)
        result = calculate_business_days_with_half_day(
            datetime(2025, 1, 2), datetime(2025, 1, 2), None, None
        )
        assert result == 1.0

    def test_same_day_no_time_weekend(self):
        """Test same day with no time indicator on weekend."""
        # Saturday (Jan 4, 2025)
        result = calculate_business_days_with_half_day(
            datetime(2025, 1, 4), datetime(2025, 1, 4), None, None
        )
        assert result == 0.0

    def test_afternoon_to_morning_cross_week(self):
        """Test 1월 2일 오후 ~ 1월 10일 오전."""
        # Thu(1/2) 오후(0.5) + Fri(1/3, full) + Mon-Thu(1/6-1/9, 4 days) + Fri(1/10) 오전(0.5)
        # = 0.5 + 1 + 4 + 0.5 = 6.0
        result = calculate_business_days_with_half_day(
            datetime(2025, 1, 2), datetime(2025, 1, 10), "오후", "오전"
        )
        assert result == 6.0

    def test_afternoon_to_full_day(self):
        """Test 1월 3일 오후 ~ 1월 5일 (full day)."""
        # Fri(1/3) 오후(0.5) + Mon(1/6) full(1.0) = 1.5
        # Wait, 1/3 is Friday, 1/5 is Sunday
        # Fri(1/3) 오후(0.5) + [Sat-Sun skipped] + Mon(1/5)?
        # Let me recalculate: Jan 2025 calendar
        # 1/3/2025 is Friday, 1/5/2025 is Sunday
        # Fri(1/3) 오후(0.5) + [Sat(1/4), Sun(1/5) = weekend] = 0.5
        result = calculate_business_days_with_half_day(
            datetime(2025, 1, 3), datetime(2025, 1, 5), "오후", None
        )
        assert result == 0.5

    def test_full_week_no_half_days(self):
        """Test full week without half-days."""
        # Mon(1/6) ~ Fri(1/10) = 5 business days
        result = calculate_business_days_with_half_day(
            datetime(2025, 1, 6), datetime(2025, 1, 10), None, None
        )
        assert result == 5.0

    def test_weekend_start(self):
        """Test starting on weekend (should not count)."""
        # Sat(1/4) 오후 ~ Mon(1/6) = only Mon counts (1.0)
        result = calculate_business_days_with_half_day(
            datetime(2025, 1, 4), datetime(2025, 1, 6), "오후", None
        )
        assert result == 1.0

    def test_weekend_end(self):
        """Test ending on weekend (should not count)."""
        # Fri(1/3) ~ Sun(1/5) 오전 = only Fri counts (1.0)
        result = calculate_business_days_with_half_day(
            datetime(2025, 1, 3), datetime(2025, 1, 5), None, "오전"
        )
        assert result == 1.0


class TestCalculateBusinessDays:
    """Tests for calculate_business_days function."""

    def test_weekdays_only(self):
        """Test calculating business days with only weekdays."""
        # Monday (2025-01-06) to Friday (2025-01-10) = 5 business days
        start = datetime(2025, 1, 6)
        end = datetime(2025, 1, 10)
        assert calculate_business_days(start, end) == 5

    def test_with_new_year_holiday(self):
        """Test with New Year's Day (1/1) which is a holiday."""
        # Wed(1/1, holiday) ~ Fri(1/3) = 2 business days (Thu+Fri)
        start = datetime(2025, 1, 1)
        end = datetime(2025, 1, 3)
        assert calculate_business_days(start, end) == 2

    def test_with_lunar_new_year(self):
        """Test with Lunar New Year (설날) holidays."""
        # 2025 Lunar New Year: 1/27-1/30 (Mon-Thu) are all holidays
        # 1/27(Mon) ~ 1/31(Fri) = [Mon-Thu all holidays] + Fri(31) = 1 day
        start = datetime(2025, 1, 27)
        end = datetime(2025, 1, 31)
        assert calculate_business_days(start, end) == 1

    def test_with_independence_day(self):
        """Test with Independence Movement Day (3/1)."""
        # 2025-03-01 is Saturday (weekend + holiday)
        # But let's test a year when it's weekday: 2024-03-01 is Friday (holiday)
        # 2024-02-28(Wed) ~ 2024-03-04(Mon) = Wed(28), Thu(29), [Fri(1) holiday], [Sat-Sun], Mon(4) = 3 days
        start = datetime(2024, 2, 28)
        end = datetime(2024, 3, 4)
        assert calculate_business_days(start, end) == 3

    def test_with_childrens_day(self):
        """Test with Children's Day (5/5) and Buddha's Birthday."""
        # 2025-05-05 is Monday (Children's Day + Buddha's Birthday - both holidays)
        # 2025-05-06 is Tuesday (Substitute holiday)
        # 2025-05-02(Fri) ~ 2025-05-06(Tue) = Fri(2), [Sat-Sun], [Mon(5) holiday], [Tue(6) holiday] = 1 day
        start = datetime(2025, 5, 2)
        end = datetime(2025, 5, 6)
        assert calculate_business_days(start, end) == 1

    def test_with_liberation_day(self):
        """Test with Liberation Day (8/15)."""
        # 2025-08-15 is Friday (holiday)
        # 2025-08-14(Thu) ~ 2025-08-18(Mon) = Thu(14), [Fri(15) holiday], [Sat-Sun], Mon(18) = 2 days
        start = datetime(2025, 8, 14)
        end = datetime(2025, 8, 18)
        assert calculate_business_days(start, end) == 2

    def test_single_weekday(self):
        """Test single weekday."""
        # Monday only
        start = datetime(2025, 1, 6)
        end = datetime(2025, 1, 6)
        assert calculate_business_days(start, end) == 1

    def test_weekend_only(self):
        """Test weekend only (should be 0 business days)."""
        # Saturday (2025-01-04) to Sunday (2025-01-05) = 0 business days
        start = datetime(2025, 1, 4)
        end = datetime(2025, 1, 5)
        assert calculate_business_days(start, end) == 0

    def test_single_weekend_day(self):
        """Test single weekend day (should be 0 business days)."""
        # Saturday only
        start = datetime(2025, 1, 4)
        end = datetime(2025, 1, 4)
        assert calculate_business_days(start, end) == 0

        # Sunday only
        start = datetime(2025, 1, 5)
        end = datetime(2025, 1, 5)
        assert calculate_business_days(start, end) == 0

    def test_friday_to_monday(self):
        """Test from Friday to next Monday (skip weekend)."""
        # Friday (2025-01-03) to Monday (2025-01-06) = 2 business days
        start = datetime(2025, 1, 3)
        end = datetime(2025, 1, 6)
        assert calculate_business_days(start, end) == 2

    def test_cross_weekend(self):
        """Test date range crossing weekend."""
        # Thursday (2025-01-02) to Tuesday (2025-01-07) = 4 business days
        # Thu(2), Fri(3), [Sat-Sun skipped], Mon(6), Tue(7)
        start = datetime(2025, 1, 2)
        end = datetime(2025, 1, 7)
        assert calculate_business_days(start, end) == 4

    def test_full_week(self):
        """Test full week (Mon-Sun)."""
        # Monday (2025-01-06) to Sunday (2025-01-12) = 5 business days
        start = datetime(2025, 1, 6)
        end = datetime(2025, 1, 12)
        assert calculate_business_days(start, end) == 5

    def test_two_full_weeks(self):
        """Test two full weeks."""
        # Monday (2025-01-06) to Sunday (2025-01-19) = 10 business days
        start = datetime(2025, 1, 6)
        end = datetime(2025, 1, 19)
        assert calculate_business_days(start, end) == 10

    def test_end_before_start(self):
        """Test when end date is before start date."""
        start = datetime(2025, 1, 10)
        end = datetime(2025, 1, 6)
        assert calculate_business_days(start, end) == 0

    def test_cross_year_boundary(self):
        """Test date range crossing year boundary."""
        # Tuesday (2024-12-31) to Thursday (2025-01-02)
        # Tue(12/31), Wed(1/1 holiday), Thu(1/2) = 2 business days
        start = datetime(2024, 12, 31)
        end = datetime(2025, 1, 2)
        assert calculate_business_days(start, end) == 2

    def test_year_end_weekend(self):
        """Test year-end weekend."""
        # Saturday (2024-12-28) to Monday (2024-12-30) = 1 business day (Mon only)
        start = datetime(2024, 12, 28)
        end = datetime(2024, 12, 30)
        assert calculate_business_days(start, end) == 1

    def test_real_scenario_dec_to_jan(self):
        """Test real scenario: Dec 31 (Tue) to Jan 2 (Thu)."""
        # December 31, 2024 (Tuesday) to January 2, 2025 (Thursday)
        # Tue(31), Wed(1/1 holiday), Thu(2) = 2 business days
        start = datetime(2024, 12, 31)
        end = datetime(2025, 1, 2)
        assert calculate_business_days(start, end) == 2


class TestParseSingleDateWithTimeKorean:
    """Tests for parse_single_date_with_time_korean function."""

    def test_single_date_with_morning(self):
        """Test parsing single date with 오전 (morning)."""
        current_date = datetime(2025, 11, 1)
        result, time_indicator, error = parse_single_date_with_time_korean("11월 4일 오전", current_date)
        assert result == datetime(2025, 11, 4)
        assert time_indicator == "오전"
        assert error is None

    def test_single_date_with_afternoon(self):
        """Test parsing single date with 오후 (afternoon)."""
        current_date = datetime(2025, 11, 1)
        result, time_indicator, error = parse_single_date_with_time_korean("11월 4일 오후", current_date)
        assert result == datetime(2025, 11, 4)
        assert time_indicator == "오후"
        assert error is None

    def test_single_date_without_time(self):
        """Test parsing single date without time indicator."""
        current_date = datetime(2025, 11, 1)
        result, time_indicator, error = parse_single_date_with_time_korean("11월 4일", current_date)
        assert result == datetime(2025, 11, 4)
        assert time_indicator is None
        assert error is None

    def test_today_with_morning(self):
        """Test parsing relative date '오늘' with 오전."""
        current_date = datetime(2025, 11, 4)
        result, time_indicator, error = parse_single_date_with_time_korean("오늘 오전", current_date)
        assert result == datetime(2025, 11, 4)
        assert time_indicator == "오전"
        assert error is None


class TestParseDurationKoreanFixed:
    """Tests for fixed parse_duration_korean function (avoiding date matching)."""

    def test_half_day_keywords_priority(self):
        """Test that half-day keywords have priority over numeric patterns."""
        # This is the critical test case from the bug report
        assert parse_duration_korean("11월 4일 오전 반차") == 0.5
        assert parse_duration_korean("11월 4일 오후 반차") == 0.5
        assert parse_duration_korean("11월 4일 오전") == 0.5
        assert parse_duration_korean("11월 4일 오후") == 0.5

    def test_explicit_duration_still_works(self):
        """Test that explicit durations still work correctly."""
        assert parse_duration_korean("2일 휴가") == 2.0
        assert parse_duration_korean("3일 연차") == 3.0
        assert parse_duration_korean("하루 휴가") == 1.0

    def test_date_not_confused_with_duration(self):
        """Test that dates are not confused with duration."""
        # "11월 4일" should not match as "4일" duration when 오전/오후/반차 present
        assert parse_duration_korean("11월 4일 반차 개인 사유") == 0.5
        assert parse_duration_korean("10월 23일 오전 반차") == 0.5
