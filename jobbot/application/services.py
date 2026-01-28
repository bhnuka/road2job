from dataclasses import dataclass
from typing import Dict, List

from jobbot.domain.extraction import build_notes, detect_work_type, extract_location, extract_salary
from jobbot.domain.models import Job, JobListing
from jobbot.domain.scoring import compute_score


@dataclass(frozen=True)
class MatchDefaults:
    location: str
    work_type: str
    notes_max_chars: int
    source_defaults: Dict[str, Dict[str, str]]


class JobMatcher:
    def __init__(self, min_score: float, defaults: MatchDefaults) -> None:
        self._min_score = min_score
        self._defaults = defaults

    def match(self, listings: List[JobListing], keywords: List[str]) -> List[Job]:
        matched: List[Job] = []
        for listing in listings:
            source_default = self._defaults.source_defaults.get(listing.source, {})
            text_blob = f"{listing.title} {listing.company} {listing.summary}"
            score = compute_score(text_blob, keywords, title=listing.title)
            if score < self._min_score:
                continue
            location = (
                extract_location(listing.summary)
                or source_default.get("location", "")
                or self._defaults.location
            )
            work_type = detect_work_type(
                text_blob, source_default.get("work_type", "") or self._defaults.work_type
            )
            salary = extract_salary(listing.summary)
            notes = build_notes(listing.summary, self._defaults.notes_max_chars)
            matched.append(
                Job(
                    title=listing.title,
                    company=listing.company,
                    location=location,
                    work_type=work_type,
                    url=listing.url,
                    source=listing.source,
                    date_posted=listing.date_posted,
                    salary=salary,
                    summary=notes,
                    score=score,
                )
            )
        return matched
