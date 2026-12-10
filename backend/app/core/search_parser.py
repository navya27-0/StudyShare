import re
from dataclasses import dataclass

from app.models.enums import ResourceType

_UNIT_PATTERN = re.compile(r"\b(?:unit|u)\s*[-:]?\s*(\d{1,2})\b", re.IGNORECASE)
_SEMESTER_PATTERN = re.compile(r"\b(?:semester|sem)\s*[-:]?\s*([1-8])\b", re.IGNORECASE)
_STOPWORDS = {"unit", "sem", "semester", "the", "and", "for", "of", "in"}


@dataclass(frozen=True)
class ParsedSearchQuery:
    """Structured representation of a student search string."""

    raw_query: str
    remaining_text: str
    unit_number: int | None
    semester: int | None
    tokens: list[str]
    synonym_types: list[ResourceType]


def parse_search_query(raw_query: str) -> ParsedSearchQuery:
    """
    Extract explicit syllabus constraints (e.g. 'unit 3', 'semester 5') before generic
    token cleanup so single-digit unit numbers are never discarded.
    """
    cleaned = raw_query.strip()
    q_lower = cleaned.lower()

    unit_number: int | None = None
    unit_match = _UNIT_PATTERN.search(q_lower)
    if unit_match:
        unit_number = int(unit_match.group(1))
        q_lower = _UNIT_PATTERN.sub(" ", q_lower, count=1)

    semester: int | None = None
    sem_match = _SEMESTER_PATTERN.search(q_lower)
    if sem_match:
        semester = int(sem_match.group(1))
        q_lower = _SEMESTER_PATTERN.sub(" ", q_lower, count=1)

    remaining_text = " ".join(q_lower.split())

    synonym_types: list[ResourceType] = []
    if any(
        term in remaining_text
        for term in (
            "pyq",
            "past paper",
            "last year",
            "question paper",
            "exam paper",
            "midterm",
        )
    ):
        synonym_types.extend([ResourceType.PAPER, ResourceType.QUESTION_BANK])
    if any(term in remaining_text for term in ("lab", "manual", "practical", "code")):
        synonym_types.append(ResourceType.LAB_RECORD)
    if any(term in remaining_text for term in ("note", "lecture", "slide", "summary")):
        synonym_types.append(ResourceType.NOTES)

    tokens: list[str] = []
    for raw_tok in remaining_text.replace("-", " ").split():
        tok = raw_tok.strip(".,;:!?()[]{}")
        if not tok or tok in _STOPWORDS:
            continue
        if len(tok) >= 2 or tok.isdigit():
            tokens.append(tok)

    return ParsedSearchQuery(
        raw_query=cleaned,
        remaining_text=remaining_text,
        unit_number=unit_number,
        semester=semester,
        tokens=tokens,
        synonym_types=synonym_types,
    )
