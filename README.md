# Road2Job - Job Bot

A local script that pulls jobs from RSS feeds, scores them against your resume + role keywords, and appends new jobs to a Google Sheet without duplicates.

## Quick start

1) Create a virtual env and install deps with `uv`:

```
uv venv
.\.venv\Scripts\Activate.ps1
uv sync
```

To refresh the lockfile:

```
uv lock
```

2) Copy the config and edit it:

```
copy config.example.yaml config.yaml
```

Update:
- `sheet_url`
- `credentials_path`
- `sheet_worksheet` (optional)
- `field_map` to match your sheet headers
- `sources` (RSS feeds you want to pull from)

3) Google Sheets setup (service account)

- Create a Google Cloud project.
- Enable **Google Sheets API**.
- Create a **Service Account** and download the JSON key.
- Put the JSON in `credentials/service_account.json`.
- Share your sheet with the service account email (Editor access).

4) Run a dry run first:

```
python jobbot.py --config config.yaml --resume path\to\resume.pdf --interactive --dry-run
```

5) If it looks good, run it for real:

```
python jobbot.py --config config.yaml --resume path\to\resume.pdf --interactive
```

## UI (optional)

Run `python ui_app.py` for a local setup window. It writes to `config.yaml`.

For live updates while testing, run `python ui_app_watch.py` (it watches `config.yaml` and refreshes the UI).

## How matching works

- Resume keywords are extracted by matching against `skills.json`.
- Role terms + custom keywords are always included.
- Jobs are scored by keyword overlap in title + summary.
- `min_score` in config controls how strict matching is.
- Edit `skills.json` to add or remove skills.
- `write_mode: first_empty` fills from the first empty row after headers (good for templates with pre-formatted rows).
- `default_work_type` / `default_location` let you prefill those columns for all jobs.
- `notes_max_chars` limits how much goes into Notes.

## Architecture

Layered modules live under `jobbot/`:
- `presentation/` CLI and user interaction
- `application/` use cases and matching logic
- `domain/` core models and parsing/scoring rules
- `infrastructure/` external adapters (RSS, Google Sheets, file loaders)

This keeps business rules isolated from I/O and makes it easier to swap sources or storage later.

## Sheet headers and mapping

The script reads row 1 as headers. Map internal fields to your header names in `config.yaml`:

```
field_map:
  title: "Job Title"
  company: "Company"
  location: "Location"
  url: "URL"
  source: "Source"
  date_posted: "Date Posted"
  date_added: "Date Added"
  summary: "Notes"
  score: "Match Score"
```

To see your live headers:

```
python jobbot.py --config config.yaml --print-headers
```

## Role selection UX

- Default roles live in `roles.json`.
- Use `--interactive` to pick roles with checkboxes and add custom keywords.
- Or pass `--roles` / `--keywords` as comma-separated lists.

Example:

```
python jobbot.py --config config.yaml --resume resume.docx --roles "Software Engineer,Data Engineer" --keywords "python,aws"
```

## Adding job sources

Sources are RSS feeds so you stay within common public syndication rules. Example:

```
sources:
  - name: "WeWorkRemotely"
    type: "rss"
    url: "https://weworkremotely.com/remote-jobs.rss"
```

Respect each site's terms of use and attribution requirements.

## Dedupe behavior

- Uses `dedupe_fields` in config (default: `url`).
- If a job already exists in the sheet, it won't be added again.

## Troubleshooting

- `No header row found`: add headers to row 1.
- `questionary is not installed`: run `uv sync` or skip `--interactive`.
- `pypdf/python-docx` errors: install project dependencies.
