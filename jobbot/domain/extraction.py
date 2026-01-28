import re
from typing import Iterable

from .text import clean_whitespace, sanitize_text


def extract_labeled_value(text: str, labels: Iterable[str]) -> str:
    if not text:
        return ""
    for label in labels:
        pattern = rf"{re.escape(label)}\s*[:\-]\s*([^|.;]{2,80})"
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return clean_whitespace(match.group(1))
    return ""


def extract_location(text: str) -> str:
    text = sanitize_text(text)
    location = extract_labeled_value(text, ["Location", "Region", "Where"])
    if location:
        return location
    lowered = text.lower()
    if "worldwide" in lowered or "anywhere" in lowered:
        return "Worldwide"
    if "usa only" in lowered or "u.s. only" in lowered or "us only" in lowered:
        return "USA"
    if "united states" in lowered or re.search(r"\bus\b", lowered):
        return "USA"
    if "europe" in lowered or "eu only" in lowered:
        return "Europe"
    if "uk" in lowered or "united kingdom" in lowered:
        return "UK"
    return ""


def detect_work_type(text: str, default_work_type: str) -> str:
    lowered = (text or "").lower()
    if "hybrid" in lowered:
        return "Hybrid"
    if "on-site" in lowered or "onsite" in lowered or "on site" in lowered or "in office" in lowered:
        return "On-site"
    if "remote" in lowered or "work from home" in lowered or "wfh" in lowered:
        return "Remote"
    if default_work_type:
        return default_work_type
    return ""


def extract_salary(text: str) -> str:
    text = sanitize_text(text)
    labeled = extract_labeled_value(text, ["Salary", "Compensation", "Pay", "Rate"])
    if labeled:
        return labeled
    money_match = re.search(
        r"(\$\s?\d[\d,]*(?:\s?-\s?\$?\d[\d,]*)?\s?(?:k|K)?\s?(?:/yr|/year|per year|per annum|USD)?)",
        text,
        flags=re.IGNORECASE,
    )
    if money_match:
        return clean_whitespace(money_match.group(1))
    code_match = re.search(r"(\d[\d,]*(?:\s?-\s?\d[\d,]*)?\s?(?:USD|EUR|GBP|AUD|CAD))", text)
    if code_match:
        return clean_whitespace(code_match.group(1))
    return ""


def build_notes(summary_text: str, max_chars: int) -> str:
    text = sanitize_text(summary_text)
    if not text:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    note = sentences[0] if sentences else text
    if len(note) < 40 and len(sentences) > 1:
        candidate = f"{note} {sentences[1]}"
        note = candidate
    note = clean_whitespace(note)
    if max_chars and len(note) > max_chars:
        note = note[: max_chars - 3].rstrip() + "..."
    return note
