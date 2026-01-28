import json
import subprocess
import sys
from pathlib import Path

import webview
import yaml


class Api:
    def __init__(self, base_dir: Path, config_path: Path) -> None:
        self._base_dir = base_dir
        self._config_path = config_path

    def load_config(self):
        data = self._read_config()
        return {
            "sheet_url": data.get("sheet_url", ""),
            "credentials_path": data.get("credentials_path", ""),
            "resume_path": data.get("resume_path", ""),
            "roles": data.get("roles", []),
            "custom_keywords": data.get("custom_keywords", []),
        }

    def save_config(self, payload):
        data = self._read_config()
        if "sheet_url" in payload:
            data["sheet_url"] = (payload.get("sheet_url") or "").strip()
        if "credentials_path" in payload and payload.get("credentials_path"):
            data["credentials_path"] = self._normalize_path(payload.get("credentials_path"))
        if "resume_path" in payload and payload.get("resume_path"):
            data["resume_path"] = self._normalize_path(payload.get("resume_path"))
        if "roles" in payload:
            data["roles"] = payload.get("roles") or []
        if "custom_keywords" in payload:
            data["custom_keywords"] = payload.get("custom_keywords") or []

        self._config_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        return {"ok": True, "message": "Saved config.yaml."}

    def pick_credentials(self):
        return self._pick_file("Credentials JSON", "json")

    def pick_resume(self):
        return self._pick_file("Resume", "pdf;docx;txt")

    def run_jobbot(self, dry_run: bool):
        data = self._read_config()
        cmd = [sys.executable, "jobbot.py", "--config", str(self._config_path)]
        resume_path = data.get("resume_path") or ""
        if resume_path:
            resolved = self._resolve_path(resume_path)
            cmd.extend(["--resume", str(resolved)])
        if dry_run:
            cmd.append("--dry-run")

        result = subprocess.run(
            cmd,
            cwd=self._base_dir,
            capture_output=True,
            text=True,
        )
        output = (result.stdout or "") + ("\n" + result.stderr if result.stderr else "")
        return {"ok": result.returncode == 0, "output": output.strip()}

    def _read_config(self):
        if not self._config_path.exists():
            return {}
        return yaml.safe_load(self._config_path.read_text(encoding="utf-8")) or {}

    def _resolve_path(self, path_value: str) -> Path:
        path = Path(path_value)
        if path.is_absolute():
            return path
        return (self._base_dir / path).resolve()

    def _normalize_path(self, path_value: str) -> str:
        if not path_value:
            return ""
        path = Path(path_value)
        try:
            rel = path.resolve().relative_to(self._base_dir)
            return str(rel)
        except Exception:
            return str(path)

    def _pick_file(self, title: str, extensions: str):
        window = webview.windows[0]
        result = window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=[(title, extensions)],
        )
        if not result:
            return ""
        return result[0]
