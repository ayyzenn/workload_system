"""On-disk backup layout under the repo ``backup/`` folder."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.config import BACKEND_DIR

# Repo root: …/work_load (parent of backend/)
REPO_ROOT = BACKEND_DIR.parent
BACKUP_DIR = REPO_ROOT / "backup"
SETTINGS_BACKUP_DIR = BACKUP_DIR / "settings"
PREFERENCES_BACKUP_DIR = BACKUP_DIR / "preferences"


def ensure_backup_subdir(subdir: Path) -> Path:
    """Create ``backup/<subdir>/`` (and parents) if missing."""
    subdir.mkdir(parents=True, exist_ok=True)
    return subdir


def relative_to_repo(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def write_json_backup(directory: Path, filename: str, payload: dict[str, Any]) -> dict[str, str]:
    """
    Write UTF-8 JSON into a backup subfolder.

    Returns ``filename`` and repo-relative ``path``.
    """
    ensure_backup_subdir(directory)
    path = directory / filename
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return {"filename": filename, "path": relative_to_repo(path)}


def write_bytes_backup(directory: Path, filename: str, content: bytes) -> dict[str, str]:
    """Write binary content into a backup subfolder."""
    ensure_backup_subdir(directory)
    path = directory / filename
    path.write_bytes(content)
    return {"filename": filename, "path": relative_to_repo(path)}
