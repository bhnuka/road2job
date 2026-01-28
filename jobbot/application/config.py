from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import yaml


@dataclass(frozen=True)
class Config:
    base_dir: Path
    sheet_url: str
    sheet_worksheet: str
    credentials_path: str
    resume_path: str
    dedupe_fields: List[str]
    min_score: float
    roles: List[str]
    custom_keywords: List[str]
    sources: List[Dict]
    field_map: Dict[str, str]
    default_location: str
    default_work_type: str
    write_mode: str
    notes_max_chars: int
    skills_path: str
    roles_path: str

    def resolve_path(self, value: str) -> Path:
        raw = Path(value)
        if raw.is_absolute():
            return raw
        return (self.base_dir / raw).resolve()


DEFAULTS = {
    "sources": [],
    "roles": [],
    "custom_keywords": [],
    "field_map": {},
    "min_score": 0,
    "dedupe_fields": ["url"],
    "default_location": "",
    "default_work_type": "",
    "write_mode": "first_empty",
    "notes_max_chars": 200,
    "skills_path": "skills.json",
    "roles_path": "roles.json",
    "sheet_worksheet": "",
    "resume_path": "",
}


def load_config(path: Path) -> Config:
    base_dir = path.resolve().parent
    if not path.exists():
        raise FileNotFoundError(f"Config not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    merged = dict(DEFAULTS)
    merged.update(data)

    return Config(
        base_dir=base_dir,
        sheet_url=str(merged.get("sheet_url", "")),
        sheet_worksheet=str(merged.get("sheet_worksheet", "")),
        credentials_path=str(merged.get("credentials_path", "")),
        resume_path=str(merged.get("resume_path", "")),
        dedupe_fields=list(merged.get("dedupe_fields", [])),
        min_score=float(merged.get("min_score", 0)),
        roles=list(merged.get("roles", [])),
        custom_keywords=list(merged.get("custom_keywords", [])),
        sources=list(merged.get("sources", [])),
        field_map=dict(merged.get("field_map", {})),
        default_location=str(merged.get("default_location", "")),
        default_work_type=str(merged.get("default_work_type", "")),
        write_mode=str(merged.get("write_mode", "first_empty")),
        notes_max_chars=int(merged.get("notes_max_chars", 200)),
        skills_path=str(merged.get("skills_path", "skills.csv")),
        roles_path=str(merged.get("roles_path", "roles.json")),
    )
