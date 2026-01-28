import json
from pathlib import Path
from typing import List


def load_roles_json(path: str) -> List[str]:
    return _load_named_list(path, "roles")


def load_skills_json(path: str) -> List[str]:
    return _load_named_list(path, "skills")


def _load_named_list(path: str, key: str) -> List[str]:
    file_path = Path(path)
    if not file_path.exists():
        return []
    data = json.loads(file_path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        items = data.get(key, [])
    elif isinstance(data, list):
        items = data
    else:
        items = []
    return [str(item).strip() for item in items if str(item).strip()]
