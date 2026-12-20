"""BUG-07: GET and POST preference Excel exports share entry-year filter semantics."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_preference_service
from app.schemas.preferences import PreferenceBackupExportResult
from app.services.preference_board_excel import parse_entry_year_filters


@pytest.mark.parametrize(
    "entry_year,entry_years,expected",
    [
        (None, None, None),
        (2024, None, [2024]),
        (None, "2025,2026", [2025, 2026]),
        (2024, "2025,2024", [2024, 2025]),
        (None, " 2025 , , 2023 ", [2023, 2025]),
    ],
)
def test_parse_entry_year_filters_union(
    entry_year: int | None,
    entry_years: str | None,
    expected: list[int] | None,
) -> None:
    assert parse_entry_year_filters(entry_year, entry_years) == expected


class _CapturingPreferenceService:
    def __init__(self) -> None:
        self.excel_kwargs: dict | None = None
        self.backup_kwargs: dict | None = None

    def export_board_excel(self, term_id: int, **kwargs: object) -> tuple[bytes, str, dict]:
        self.excel_kwargs = {"term_id": term_id, **kwargs}
        return b"xlsx", "Fall 2026", {"offering_kind": "both"}

    def export_board_excel_to_backup(
        self, term_id: int, **kwargs: object
    ) -> PreferenceBackupExportResult:
        self.backup_kwargs = {"term_id": term_id, **kwargs}
        return PreferenceBackupExportResult(
            success=True,
            message="ok",
            path="/tmp/x.xlsx",
            filename="x.xlsx",
            term_id=term_id,
        )


def _assert_years(captured: dict | None, expected: list[int] | None) -> None:
    assert captured is not None
    assert captured["entry_years"] == expected


@pytest.mark.parametrize(
    "params,expected",
    [
        ({}, None),
        ({"entry_year": 2024}, [2024]),
        ({"entry_years": "2025,2026"}, [2025, 2026]),
        ({"entry_year": 2024, "entry_years": "2025,2024"}, [2024, 2025]),
    ],
)
def test_get_and_post_excel_export_same_year_filter(
    client: TestClient,
    params: dict,
    expected: list[int] | None,
) -> None:
    service = _CapturingPreferenceService()
    client.app.dependency_overrides[get_preference_service] = lambda: service
    query = {"term_id": 1, **params}

    get_response = client.get("/api/v1/preferences/export/excel/file", params=query)
    assert get_response.status_code == 200
    _assert_years(service.excel_kwargs, expected)

    post_response = client.post("/api/v1/preferences/export/excel", params=query)
    assert post_response.status_code == 200
    _assert_years(service.backup_kwargs, expected)
