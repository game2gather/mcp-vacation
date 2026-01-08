"""Parser for Korean vacation request document filenames."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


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


def calculate_total_days(requests: list[VacationRequest]) -> float:
    """
    Calculate total vacation days from a list of requests.

    Args:
        requests: List of VacationRequest objects

    Returns:
        Total vacation days
    """
    return sum(request.days for request in requests)
