import argparse
import datetime as dt
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import feedparser
import yaml
from bs4 import BeautifulSoup
from dateutil import parser as date_parser
from google.oauth2.service_account import Credentials
import gspread
from gspread.utils import rowcol_to_a1

try:
    import questionary
except Exception:
    questionary = None


DEFAULT_CONFIG = Path("config.yaml")
ROLES_FILE = Path("roles.json")
SKILLS_FILE = Path("skills.txt")


@dataclass
class Job:
    title: str
    company: str
    location: str
    work_type: str
    url: str
    source: str
    date_posted: str
    salary: str
    summary: str
    score: float


def read_yaml(path: Path) -> Dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def read_json(path: Path) -> Dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_text(text: str) -> str:
    text = text.lower()
    text = text.replace("\u2019", "'")
    text = re.sub(r"[^a-z0-9+.#/ ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clean_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def sanitize_text(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub(r"[\u2022\u00b7]", "|", text)
    return clean_whitespace(text)


def keyword_in_text(keyword: str, text: str) -> bool:
    if not keyword:
        return False
    if re.fullmatch(r"[a-z0-9 ]+", keyword):
        return re.search(rf"\b{re.escape(keyword)}\b", text) is not None
    return keyword in text


def split_title_company(title: str) -> Tuple[str, str]:
    if ":" in title:
        parts = [p.strip() for p in title.split(":", 1)]
        if len(parts) == 2 and parts[0] and parts[1]:
            return parts[1], parts[0]
    if " at " in title.lower():
        parts = re.split(r"\s+at\s+", title, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) == 2 and parts[0] and parts[1]:
            return parts[0].strip(), parts[1].strip()
    return title.strip(), ""


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html or "", "html.parser")
    return soup.get_text(" ", strip=True)


def parse_date(value: Optional[str]) -> str:
    if not value:
        return ""
    try:
        return date_parser.parse(value).date().isoformat()
    except Exception:
        return ""


def load_resume_text(path: Optional[str]) -> str:
    if not path:
        return ""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Resume not found: {file_path}")

    ext = file_path.suffix.lower()
    if ext in {".txt", ".md"}:
        return file_path.read_text(encoding="utf-8")

    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except Exception as exc:
            raise RuntimeError("pypdf is required to parse PDFs. Install requirements.txt.") from exc
        reader = PdfReader(str(file_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    if ext == ".docx":
        try:
            from docx import Document
        except Exception as exc:
            raise RuntimeError("python-docx is required to parse DOCX files. Install requirements.txt.") from exc
        doc = Document(str(file_path))
        return "\n".join(p.text for p in doc.paragraphs)

    raise RuntimeError("Unsupported resume format. Use .txt, .pdf, or .docx")


def load_skill_list() -> List[str]:
    if not SKILLS_FILE.exists():
        return []
    skills = []
    for line in SKILLS_FILE.read_text(encoding="utf-8").splitlines():
        value = line.strip()
        if value and not value.startswith("#"):
            skills.append(value)
    return skills


def extract_keywords(resume_text: str, role_terms: List[str], custom_terms: List[str]) -> List[str]:
    keywords = set()
    for term in role_terms + custom_terms:
        if term:
            keywords.add(normalize_text(term))

    resume_norm = normalize_text(resume_text)
    skills = load_skill_list()
    for skill in skills:
        skill_norm = normalize_text(skill)
        if skill_norm and keyword_in_text(skill_norm, resume_norm):
            keywords.add(skill_norm)

    return sorted(k for k in keywords if k)


def compute_score(text: str, keywords: List[str], title: str = "") -> float:
    if not keywords:
        return 0.0
    body = normalize_text(text)
    hits = sum(1 for kw in keywords if keyword_in_text(kw, body))
    title_norm = normalize_text(title)
    title_hits = sum(1 for kw in keywords if keyword_in_text(kw, title_norm))
    score = (hits / max(len(keywords), 1)) * 100.0
    score += min(title_hits * 5.0, 20.0)
    return round(min(score, 100.0), 1)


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
    if len(note) > max_chars:
        note = note[: max_chars - 3].rstrip() + "..."
    return note


def fetch_rss_jobs(source: Dict, keywords: List[str], min_score: float, defaults: Dict[str, str]) -> List[Job]:
    url = source.get("url")
    name = source.get("name", "rss")
    if not url:
        return []

    default_location = source.get("default_location", defaults.get("location", ""))
    default_work_type = source.get("default_work_type", defaults.get("work_type", ""))
    notes_max_chars = int(defaults.get("notes_max_chars", 200))

    feed = feedparser.parse(url)
    jobs: List[Job] = []

    for entry in feed.entries:
        title_raw = entry.get("title", "").strip()
        if not title_raw:
            continue
        title, company = split_title_company(title_raw)
        summary = entry.get("summary") or entry.get("description") or ""
        summary_text = html_to_text(summary)
        link = entry.get("link", "").strip()
        posted = parse_date(entry.get("published") or entry.get("updated"))

        text_blob = f"{title} {company} {summary_text}"
        score = compute_score(text_blob, keywords, title=title)
        if score < min_score:
            continue

        location = extract_location(summary_text) or default_location
        work_type = detect_work_type(f"{title} {summary_text}", default_work_type)
        salary = extract_salary(summary_text)
        notes = build_notes(summary_text, notes_max_chars)

        jobs.append(
            Job(
                title=title,
                company=company,
                location=location,
                work_type=work_type,
                url=link,
                source=name,
                date_posted=posted,
                salary=salary,
                summary=notes,
                score=score,
            )
        )

    return jobs


def get_jobs_from_sources(
    sources: List[Dict],
    keywords: List[str],
    min_score: float,
    defaults: Dict[str, str],
) -> List[Job]:
    all_jobs: List[Job] = []
    for source in sources:
        source_type = (source.get("type") or "").lower()
        if source_type == "rss":
            all_jobs.extend(fetch_rss_jobs(source, keywords, min_score, defaults))
        else:
            print(f"Skipping unknown source type: {source_type}")
    return all_jobs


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


def jobs_to_rows(jobs: List[Job], headers: List[str], field_map: Dict[str, str]) -> List[List[str]]:
    header_map = resolve_header_map(headers)
    today = dt.date.today().isoformat()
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


def write_rows(
    worksheet,
    rows: List[List[str]],
    headers: List[str],
    field_map: Dict[str, str],
    write_mode: str,
    start_row: int,
) -> None:
    if write_mode == "append":
        worksheet.append_rows(rows, value_input_option="USER_ENTERED")
        return

    start_cell = rowcol_to_a1(start_row, 1)
    end_cell = rowcol_to_a1(start_row + len(rows) - 1, len(headers))
    worksheet.update(f"{start_cell}:{end_cell}", rows, value_input_option="USER_ENTERED")


def open_sheet(config: Dict):
    creds_path = config.get("credentials_path")
    if not creds_path:
        raise RuntimeError("config.credentials_path is required.")
    sheet_url = config.get("sheet_url")
    if not sheet_url:
        raise RuntimeError("config.sheet_url is required.")

    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    creds = Credentials.from_service_account_file(creds_path, scopes=scopes)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_url(sheet_url)
    worksheet_name = config.get("sheet_worksheet")
    if worksheet_name:
        return spreadsheet.worksheet(worksheet_name)
    return spreadsheet.sheet1


def print_headers(config: Dict) -> None:
    worksheet = open_sheet(config)
    headers = worksheet.row_values(1)
    if not headers:
        print("No header row found. Add headers to row 1, then re-run.")
        return
    print("Headers:")
    for header in headers:
        print(f"- {header}")


def load_roles_from_file() -> List[str]:
    data = read_json(ROLES_FILE)
    return data.get("roles", []) if isinstance(data, dict) else []


def interactive_role_selection() -> Tuple[List[str], List[str]]:
    if questionary is None:
        raise RuntimeError("questionary is not installed. Install requirements.txt or pass --roles.")

    roles = load_roles_from_file()
    if not roles:
        return [], []

    selected = questionary.checkbox(
        "Select target roles (space to toggle, enter to submit)",
        choices=roles,
    ).ask()
    if selected is None:
        selected = []

    extras = questionary.text("Add custom keywords (comma-separated), optional:").ask() or ""
    custom = [s.strip() for s in extras.split(",") if s.strip()]
    return selected, custom


def load_config(path: Path) -> Dict:
    config = read_yaml(path)
    config.setdefault("sources", [])
    config.setdefault("roles", [])
    config.setdefault("custom_keywords", [])
    config.setdefault("field_map", {})
    config.setdefault("min_score", 0)
    config.setdefault("dedupe_fields", ["url"])
    config.setdefault("default_location", "")
    config.setdefault("default_work_type", "")
    config.setdefault("write_mode", "first_empty")
    config.setdefault("notes_max_chars", 200)
    return config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Job scraping bot -> Google Sheets")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="Path to config.yaml")
    parser.add_argument("--resume", default="", help="Path to resume (.pdf, .docx, .txt)")
    parser.add_argument("--roles", default="", help="Comma-separated role names")
    parser.add_argument("--keywords", default="", help="Comma-separated custom keywords")
    parser.add_argument("--interactive", action="store_true", help="Interactive role selection")
    parser.add_argument("--print-headers", action="store_true", help="Print sheet headers and exit")
    parser.add_argument("--dry-run", action="store_true", help="Show matches without writing to sheet")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config_path = Path(args.config)
    config = load_config(config_path)

    if args.print_headers:
        print_headers(config)
        return

    role_terms = list(config.get("roles", []))
    custom_terms = list(config.get("custom_keywords", []))

    if args.roles:
        role_terms.extend([s.strip() for s in args.roles.split(",") if s.strip()])
    if args.keywords:
        custom_terms.extend([s.strip() for s in args.keywords.split(",") if s.strip()])

    if args.interactive or (not role_terms and not custom_terms):
        selected, custom = interactive_role_selection()
        role_terms.extend(selected)
        custom_terms.extend(custom)

    resume_text = ""
    if args.resume:
        resume_text = load_resume_text(args.resume)

    keywords = extract_keywords(resume_text, role_terms, custom_terms)
    if not keywords:
        print("No keywords found. Provide --resume or --roles/--keywords.")
        return

    sources = config.get("sources", [])
    min_score = float(config.get("min_score", 0))

    defaults = {
        "location": config.get("default_location", ""),
        "work_type": config.get("default_work_type", ""),
        "notes_max_chars": config.get("notes_max_chars", 200),
    }
    jobs = get_jobs_from_sources(sources, keywords, min_score, defaults)

    if not jobs:
        print("No matching jobs found.")
        return

    jobs = sorted(jobs, key=lambda j: j.score, reverse=True)

    if args.dry_run:
        print(f"Matched {len(jobs)} jobs (dry run):")
        for job in jobs[:25]:
            print(f"- {job.title} ({job.company}) [{job.score}] {job.url}")
        return

    worksheet = open_sheet(config)
    all_rows = worksheet.get_all_values()
    if not all_rows:
        print("Sheet is empty. Add headers in row 1 and re-run.")
        return

    headers = all_rows[0]
    existing_rows = all_rows[1:]
    field_map = config.get("field_map", {})
    dedupe_fields = config.get("dedupe_fields", ["url"])

    existing_keys = build_dedupe_set(existing_rows, headers, field_map, dedupe_fields)
    new_jobs = []
    for job in jobs:
        key = job_key(job, dedupe_fields)
        if key and key in existing_keys:
            continue
        new_jobs.append(job)

    if not new_jobs:
        print("No new jobs to add.")
        return

    rows = jobs_to_rows(new_jobs, headers, field_map)
    write_mode = str(config.get("write_mode", "first_empty")).lower()
    start_row = find_next_write_row(existing_rows, headers, field_map)
    write_rows(worksheet, rows, headers, field_map, write_mode, start_row)
    print(f"Added {len(rows)} new jobs to the sheet.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}")
        sys.exit(1)
