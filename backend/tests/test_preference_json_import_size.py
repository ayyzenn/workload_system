"""SEC-03: Preference JSON import enforces the shared upload size limit."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.api.deps import get_preference_service
from app.core.config import get_settings
from app.schemas.preferences import PreferenceImportReport


class _FakeImportService:
    def __init__(self) -> None:
        self.calls: list[tuple[int, object]] = []

    def import_board(self, term_id: int, raw: object) -> PreferenceImportReport:
        self.calls.append((term_id, raw))
        return PreferenceImportReport(
            term_id=term_id,
            term_name="Fall 2026",
            created=1,
            removed=0,
        )


def _import(client: TestClient, content: bytes, filename: str = "board.json"):
    return client.post(
        "/api/v1/preferences/import",
        params={"term_id": 1},
        files={"file": (filename, content, "application/json")},
    )


def test_valid_small_json_import_succeeds(client: TestClient) -> None:
    service = _FakeImportService()
    client.app.dependency_overrides[get_preference_service] = lambda: service
    payload = {"format": "fwms-preferences", "offerings": []}
    response = _import(client, json.dumps(payload).encode("utf-8"))
    assert response.status_code == 200
    body = response.json()
    assert body["term_id"] == 1
    assert body["created"] == 1
    assert service.calls == [(1, payload)]


def test_oversized_json_import_rejected(client: TestClient, monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "max_upload_bytes", 32)
    service = _FakeImportService()
    client.app.dependency_overrides[get_preference_service] = lambda: service
    raw = b"{" + (b"a" * 64) + b"}"
    response = _import(client, raw)
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["message"] == "Uploaded file exceeds size limit"
    assert body["details"]["max_bytes"] == 32
    assert service.calls == []


def test_malformed_json_import_rejected(client: TestClient) -> None:
    service = _FakeImportService()
    client.app.dependency_overrides[get_preference_service] = lambda: service
    response = _import(client, b"{not-json")
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["message"] == "Import file must be UTF-8 JSON"
    assert service.calls == []


def test_empty_json_import_rejected(client: TestClient) -> None:
    service = _FakeImportService()
    client.app.dependency_overrides[get_preference_service] = lambda: service
    response = _import(client, b"")
    assert response.status_code == 422
    body = response.json()
    assert body["message"] == "Uploaded file is empty"
    assert service.calls == []
