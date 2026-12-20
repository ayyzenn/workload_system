"""Server-saved Settings / Preferences backups can be downloaded by filename."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.services.system_backup import BACKUP_TZ, _backup_filename_stamp
from app.utils import backup_storage
from app.utils.backup_storage import (
    DEFAULT_BACKUP_DIR,
    backup_root,
    preferences_backup_dir,
    resolve_backup_file,
    settings_backup_dir,
    write_json_backup,
)
from app.utils.http import download_filename_stamp, safe_download_filename

SETTINGS_NAME = "fwms-backup-2026-07-28_10-30-15_PM.json"
PREFS_NAME = "preferences_fall_2026_2026-07-28_10-30-15_pm.json"


@pytest.fixture
def backup_root_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "backup-root"
    monkeypatch.setenv("FWMS_BACKUP_DIR", str(root))
    get_settings.cache_clear()
    return root


def test_default_backup_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FWMS_BACKUP_DIR", raising=False)
    monkeypatch.setattr(get_settings(), "fwms_backup_dir", None)
    assert backup_root() == DEFAULT_BACKUP_DIR
    assert DEFAULT_BACKUP_DIR == backup_storage.REPO_ROOT / "miscellaneous" / "storage" / "backup"


def test_env_backup_root_and_path_label(backup_root_dir: Path) -> None:
    assert settings_backup_dir() == backup_root_dir / "settings"
    written = write_json_backup(settings_backup_dir(), SETTINGS_NAME, {"ok": True})
    assert written == {"filename": SETTINGS_NAME, "path": f"backup/settings/{SETTINGS_NAME}"}
    assert json.loads((backup_root_dir / "settings" / SETTINGS_NAME).read_text()) == {"ok": True}


def test_exporter_filenames_match_download_patterns(backup_root_dir: Path) -> None:
    settings_name = f"fwms-backup-{_backup_filename_stamp(datetime.now(BACKUP_TZ))}.json"
    prefs_name = safe_download_filename(
        f"preferences_BS CS / Fall'26_Draft 1_{download_filename_stamp()}",
        fallback="preferences_1",
        extension=".json",
    )
    write_json_backup(settings_backup_dir(), settings_name, {})
    write_json_backup(preferences_backup_dir(), prefs_name, {})
    assert resolve_backup_file("settings", settings_name) is not None
    assert resolve_backup_file("preferences", prefs_name) is not None


def test_download_settings_backup(client: TestClient, backup_root_dir: Path) -> None:
    write_json_backup(settings_backup_dir(), SETTINGS_NAME, {"format": "fwms.system_backup"})

    response = client.get(f"/api/v1/system/backups/settings/{SETTINGS_NAME}")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("attachment")
    assert SETTINGS_NAME in disposition
    assert response.json() == {"format": "fwms.system_backup"}


def test_download_preferences_backup(client: TestClient, backup_root_dir: Path) -> None:
    write_json_backup(preferences_backup_dir(), PREFS_NAME, {"offerings": []})

    response = client.get(f"/api/v1/preferences/backups/{PREFS_NAME}")

    assert response.status_code == 200
    assert response.headers["content-disposition"].startswith("attachment")
    assert response.json() == {"offerings": []}


def test_download_does_not_broadcast_live_sync(
    client: TestClient, backup_root_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    published: list[object] = []
    monkeypatch.setattr(
        "app.main.live_sync_hub.publish", lambda keys: published.append(keys)
    )
    write_json_backup(preferences_backup_dir(), PREFS_NAME, {})
    assert client.get(f"/api/v1/preferences/backups/{PREFS_NAME}").status_code == 200
    assert published == []


@pytest.mark.parametrize(
    "url",
    [
        "/api/v1/system/backups/settings/fwms-backup-2026-01-01_01-01-01_AM.json",
        "/api/v1/preferences/backups/preferences_missing.json",
    ],
)
def test_unknown_file_returns_404(
    client: TestClient, backup_root_dir: Path, url: str
) -> None:
    assert client.get(url).status_code == 404


def test_wrong_kind_returns_404(client: TestClient, backup_root_dir: Path) -> None:
    # A Settings backup is not reachable through the Preferences endpoint and vice versa.
    write_json_backup(settings_backup_dir(), SETTINGS_NAME, {})
    write_json_backup(preferences_backup_dir(), PREFS_NAME, {})
    assert client.get(f"/api/v1/preferences/backups/{SETTINGS_NAME}").status_code == 404
    assert client.get(f"/api/v1/system/backups/settings/{PREFS_NAME}").status_code == 404


@pytest.mark.parametrize(
    "url",
    [
        "/api/v1/system/backups/settings/..%2F..%2Fetc%2Fpasswd",
        "/api/v1/system/backups/settings/%2E%2E%2Fsecret.json",
        "/api/v1/system/backups/settings/..%5Csecret.json",
        "/api/v1/preferences/backups/..%2Fsettings%2F" + SETTINGS_NAME,
        "/api/v1/preferences/backups/preferences_..%2F..%2Fsecret.json",
        "/api/v1/preferences/backups/secret.json",
    ],
)
def test_traversal_rejected(client: TestClient, backup_root_dir: Path, url: str) -> None:
    (backup_root_dir / "secret.json").parent.mkdir(parents=True, exist_ok=True)
    (backup_root_dir / "secret.json").write_text("{}")
    write_json_backup(settings_backup_dir(), SETTINGS_NAME, {})
    write_json_backup(preferences_backup_dir(), "secret.json", {})
    assert client.get(url).status_code == 404


@pytest.mark.parametrize(
    "kind,filename",
    [
        ("settings", "../" + SETTINGS_NAME),
        ("settings", "fwms-backup-../../x.json"),
        ("preferences", "preferences_../x.json"),
        ("preferences", "preferences_a\\b.json"),
        ("preferences", "PREFERENCES_X.json"),
        ("preferences", "preferences_x.json.exe"),
        ("unknown", PREFS_NAME),
    ],
)
def test_resolve_rejects_bad_names(backup_root_dir: Path, kind: str, filename: str) -> None:
    assert resolve_backup_file(kind, filename) is None  # type: ignore[arg-type]


def test_symlink_escape_rejected(backup_root_dir: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside.json"
    outside.write_text("{}")
    prefs = preferences_backup_dir()
    prefs.mkdir(parents=True)
    (prefs / "preferences_link.json").symlink_to(outside)
    assert resolve_backup_file("preferences", "preferences_link.json") is None
