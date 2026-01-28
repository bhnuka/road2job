import argparse
import datetime as dt
from pathlib import Path
from typing import List, Tuple

from jobbot.application.config import load_config
from jobbot.application.keywords import extract_keywords
from jobbot.application.rows import build_dedupe_set, find_next_write_row, job_key, jobs_to_rows
from jobbot.application.services import JobMatcher, MatchDefaults
from jobbot.infrastructure.files.loaders import load_roles_json, load_skills_json
from jobbot.infrastructure.files.resume_reader import load_resume_text
from jobbot.infrastructure.sheets.google_sheets import GoogleSheetsRepository
from jobbot.infrastructure.sources.rss import RssSource

try:
    import questionary
except Exception:
    questionary = None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Job scraping bot -> Google Sheets")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")
    parser.add_argument("--resume", default="", help="Path to resume (.pdf, .docx, .txt)")
    parser.add_argument("--roles", default="", help="Comma-separated role names")
    parser.add_argument("--keywords", default="", help="Comma-separated custom keywords")
    parser.add_argument("--interactive", action="store_true", help="Interactive role selection")
    parser.add_argument("--print-headers", action="store_true", help="Print sheet headers and exit")
    parser.add_argument("--dry-run", action="store_true", help="Show matches without writing to sheet")
    return parser.parse_args()


def interactive_role_selection(roles: List[str]) -> Tuple[List[str], List[str]]:
    if questionary is None:
        raise RuntimeError("questionary is not installed. Install project dependencies or pass --roles.")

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


def build_sources(sources_config):
    sources = []
    source_defaults = {}
    for source in sources_config:
        source_type = str(source.get("type", "")).lower()
        if source_type != "rss":
            print(f"Skipping unknown source type: {source_type}")
            continue
        name = source.get("name", "rss")
        url = source.get("url", "")
        if not url:
            continue
        sources.append(RssSource(name=name, url=url))
        source_defaults[name] = {
            "location": str(source.get("default_location", "")),
            "work_type": str(source.get("default_work_type", "")),
        }
    return sources, source_defaults


def main() -> int:
    args = parse_args()
    config_path = Path(args.config)
    config = load_config(config_path)

    credentials_path = str(config.resolve_path(config.credentials_path))
    repo = GoogleSheetsRepository(config.sheet_url, credentials_path, config.sheet_worksheet)

    if args.print_headers:
        headers = repo.get_headers()
        if not headers:
            print("No header row found. Add headers to row 1, then re-run.")
            return 0
        print("Headers:")
        for header in headers:
            print(f"- {header}")
        return 0

    role_terms = list(config.roles)
    custom_terms = list(config.custom_keywords)

    if args.roles:
        role_terms.extend([s.strip() for s in args.roles.split(",") if s.strip()])
    if args.keywords:
        custom_terms.extend([s.strip() for s in args.keywords.split(",") if s.strip()])

    if args.interactive or (not role_terms and not custom_terms):
        roles_path = str(config.resolve_path(config.roles_path))
        available_roles = load_roles_json(roles_path)
        selected, custom = interactive_role_selection(available_roles)
        role_terms.extend(selected)
        custom_terms.extend(custom)

    resume_text = ""
    resume_value = args.resume or config.resume_path
    if resume_value:
        resume_path = Path(resume_value)
        if not resume_path.is_absolute():
            resume_path = (config.base_dir / resume_path).resolve()
        resume_text = load_resume_text(str(resume_path))

    skills_path = str(config.resolve_path(config.skills_path))
    skills = load_skills_json(skills_path)

    keywords = extract_keywords(resume_text, role_terms, custom_terms, skills)
    if not keywords:
        print("No keywords found. Provide --resume or --roles/--keywords.")
        return 0

    sources, source_defaults = build_sources(config.sources)
    listings = []
    for source in sources:
        listings.extend(source.fetch_listings())

    matcher = JobMatcher(
        min_score=config.min_score,
        defaults=MatchDefaults(
            location=config.default_location,
            work_type=config.default_work_type,
            notes_max_chars=config.notes_max_chars,
            source_defaults=source_defaults,
        ),
    )
    jobs = matcher.match(listings, keywords)

    if not jobs:
        print("No matching jobs found.")
        return 0

    jobs = sorted(jobs, key=lambda j: j.score, reverse=True)

    if args.dry_run:
        print(f"Matched {len(jobs)} jobs (dry run):")
        for job in jobs[:25]:
            print(f"- {job.title} ({job.company}) [{job.score}] {job.url}")
        return 0

    all_rows = repo.get_all_values()
    if not all_rows:
        print("Sheet is empty. Add headers in row 1 and re-run.")
        return 0

    headers = all_rows[0]
    existing_rows = all_rows[1:]
    dedupe_fields = config.dedupe_fields

    existing_keys = build_dedupe_set(existing_rows, headers, config.field_map, dedupe_fields)
    new_jobs = []
    for job in jobs:
        key = job_key(job, dedupe_fields)
        if key and key in existing_keys:
            continue
        new_jobs.append(job)

    if not new_jobs:
        print("No new jobs to add.")
        return 0

    today = dt.date.today().isoformat()
    rows = jobs_to_rows(new_jobs, headers, config.field_map, today)
    write_mode = config.write_mode.lower()

    if write_mode == "append":
        repo.append_rows(rows)
    else:
        start_row = find_next_write_row(existing_rows, headers, config.field_map)
        repo.update_rows(start_row, rows, len(headers))

    print(f"Added {len(rows)} new jobs to the sheet.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
