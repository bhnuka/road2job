from typing import Dict, List, Optional

from jobbot.domain.models import Job
from jobbot.domain.text import normalize_text


def resolve_header_map(headers: List[str]) -> Dict[str, int]:
    header_map = {}
    for idx, header in enumerate(headers):
        norm = normalize_text(header)
        if norm:
            header_map[norm] = idx
    return header_map


def resolve_column(headers: List[str], header_map: Dict[str, int], field: str, field_map: Dict[str, str]) -> Optional[int]:
    if field in field_map:
        header_name = field_map[field]
        norm = normalize_text(header_name)
        if norm in header_map:
            return header_map[norm]

    synonyms = {
        "url": ["url", "link", "job url", "job link"],
        "title": ["title", "job title", "position", "role"],
        "company": ["company", "employer", "organization"],
        "location": ["location", "city", "region"],
        "work_type": ["work type", "work arrangement", "worktype"],
        "source": ["source", "site"],
        "date_posted": ["date posted", "posted", "posted date"],
        "date_added": ["date added", "added", "date"],
        "summary": ["summary", "notes", "description"],
        "score": ["score", "match", "match score"],
        "salary": ["salary", "compensation", "pay", "rate"],
    }

    for candidate in synonyms.get(field, []):
        norm = normalize_text(candidate)
        if norm in header_map:
            return header_map[norm]

    return None


def build_dedupe_set(rows: List[List[str]], headers: List[str], field_map: Dict[str, str], dedupe_fields: List[str]) -> set:
    header_map = resolve_header_map(headers)
    indexes = []
    for field in dedupe_fields:
        idx = resolve_column(headers, header_map, field, field_map)
        if idx is not None:
            indexes.append(idx)

    dedupe = set()
    for row in rows:
        if not row:
            continue
        parts = []
        for idx in indexes:
            if idx < len(row):
                parts.append(normalize_text(row[idx]))
        if parts:
            dedupe.add("|".join(parts))
    return dedupe


def job_key(job: Job, dedupe_fields: List[str]) -> str:
    values = []
    for field in dedupe_fields:
        value = getattr(job, field, "")
        values.append(normalize_text(value))
    return "|".join(values)


def jobs_to_rows(jobs: List[Job], headers: List[str], field_map: Dict[str, str], today: str) -> List[List[str]]:
    header_map = resolve_header_map(headers)
    rows = []

    for job in jobs:
        row = ["" for _ in headers]
        for field, value in {
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "work_type": job.work_type,
            "url": job.url,
            "source": job.source,
            "date_posted": job.date_posted,
            "date_added": today,
            "summary": job.summary,
            "score": str(job.score),
            "salary": job.salary,
        }.items():
            idx = resolve_column(headers, header_map, field, field_map)
            if idx is not None:
                row[idx] = value
        rows.append(row)

    return rows


def find_next_write_row(existing_rows: List[List[str]], headers: List[str], field_map: Dict[str, str]) -> int:
    header_map = resolve_header_map(headers)
    company_col = resolve_column(headers, header_map, "company", field_map)
    url_col = resolve_column(headers, header_map, "url", field_map)
    key_col = company_col if company_col is not None else url_col
    if key_col is None:
        key_col = 0
    for idx, row in enumerate(existing_rows, start=2):
        value = row[key_col] if key_col < len(row) else ""
        if not value:
            return idx
    return len(existing_rows) + 2
