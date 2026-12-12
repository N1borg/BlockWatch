"""Find dates in free text (for freshness filtering and deadline grounding)."""
import re
from datetime import date, datetime
from typing import List, Optional

_MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), lambda m: (int(m[1]), int(m[2]), int(m[3]))),
    (re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"), lambda m: (int(m[3]), int(m[1]), int(m[2]))),
    (re.compile(rf"\b({_MONTHS})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b", re.I),
     lambda m: (int(m[3]), _month(m[1]), int(m[2]))),
    (re.compile(rf"\b(\d{{1,2}})\s+({_MONTHS})\.?,?\s+(\d{{4}})\b", re.I),
     lambda m: (int(m[3]), _month(m[2]), int(m[1]))),
]
_NO_YEAR = re.compile(rf"\b({_MONTHS})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?!,?\s*\d{{4}})", re.I)


def _month(name: str) -> int:
    return datetime.strptime(name[:3].title(), "%b").month


def find_dates(text: str, today: Optional[date] = None, infer_year: bool = True) -> List[str]:
    """ISO dates mentioned in text. 'Dec 19' (no year) is resolved to the nearest occurrence to today."""
    today = today or date.today()
    found = set()
    for rx, conv in _PATTERNS:
        for m in rx.finditer(text or ""):
            try:
                found.add(date(*conv(m)).isoformat())
            except (ValueError, TypeError):
                pass
    if infer_year:
        for m in _NO_YEAR.finditer(text or ""):
            try:
                cands = [date(today.year + k, _month(m[1]), int(m[2])) for k in (-1, 0, 1)]
                found.add(min(cands, key=lambda d: abs((d - today).days)).isoformat())
            except ValueError:
                pass
    return sorted(found)
