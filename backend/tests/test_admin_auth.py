"""SEC-01: administrative Bearer token for destructive system operations."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.core.config import get_settings
from app.core.security import require_admin
from tests.conftest import LEAK_PROBE_TOKEN, VALID_ADMIN_TOKEN

PROTECTED_POSTS = [
    ("/api/v1/system/reset", {"confirm": "RESET_ALL_DATA"}),
]
PROTECTED_DELETES = ["/api/v1/courses"]

UNAUTHORIZED_MESSAGE = "Administrative authorization required"

REPO_ROOT = Path(__file__).resolve().parents[2]


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _assert_unauthorized(response) -> None:
    assert response.status_code == 401
    body = response.json()
    assert body["code"] == "unauthorized"
    assert body["message"] == UNAUTHORIZED_MESSAGE
    dumped = str(body).lower()
    assert "almost" not in dumped
    assert VALID_ADMIN_TOKEN.lower() not in dumped
    assert LEAK_PROBE_TOKEN.lower() not in dumped


@pytest.mark.parametrize("path,payload", PROTECTED_POSTS)
def test_post_without_authorization_rejected(client, path, payload) -> None:
    response = client.post(path, json=payload)
    _assert_unauthorized(response)


@pytest.mark.parametrize("path", PROTECTED_DELETES)
def test_delete_without_authorization_rejected(client, path) -> None:
    _assert_unauthorized(client.delete(path))


@pytest.mark.parametrize("path,payload", PROTECTED_POSTS)
def test_post_invalid_token_rejected(client, path, payload) -> None:
    response = client.post(
        path,
        json=payload,
        headers=_auth_header("this-token-is-not-the-configured-one"),
    )
    _assert_unauthorized(response)


@pytest.mark.parametrize("path", PROTECTED_DELETES)
def test_delete_invalid_token_rejected(client, path) -> None:
    _assert_unauthorized(
        client.delete(path, headers=_auth_header("this-token-is-not-the-configured-one"))
    )


@pytest.mark.parametrize("path,payload", PROTECTED_POSTS)
def test_post_empty_bearer_rejected(client, path, payload) -> None:
    response = client.post(path, json=payload, headers={"Authorization": "Bearer "})
    _assert_unauthorized(response)


@pytest.mark.parametrize("path", PROTECTED_DELETES)
def test_delete_empty_bearer_rejected(client, path) -> None:
    _assert_unauthorized(client.delete(path, headers={"Authorization": "Bearer "}))


@pytest.mark.parametrize("path,payload", PROTECTED_POSTS)
def test_post_query_token_ignored(client, path, payload) -> None:
    response = client.post(
        path,
        json=payload,
        params={"token": VALID_ADMIN_TOKEN, "access_token": VALID_ADMIN_TOKEN},
    )
    _assert_unauthorized(response)


@pytest.mark.parametrize("path,payload", PROTECTED_POSTS)
def test_post_valid_token_reaches_endpoint(client, path, payload) -> None:
    response = client.post(path, json=payload, headers=_auth_header(VALID_ADMIN_TOKEN))
    assert response.status_code == 200
    body = response.json()
    assert body.get("success") is True
    assert VALID_ADMIN_TOKEN not in str(body)


@pytest.mark.parametrize("path", PROTECTED_DELETES)
def test_delete_valid_token_reaches_endpoint(client, path) -> None:
    response = client.delete(path, headers=_auth_header(VALID_ADMIN_TOKEN))
    assert response.status_code == 200
    body = response.json()
    assert "deleted_courses" in body
    assert VALID_ADMIN_TOKEN not in str(body)


def test_export_and_import_do_not_require_admin(client: TestClient) -> None:
    exported = client.post("/api/v1/system/export")
    assert exported.status_code == 200
    assert exported.json()["success"] is True

    imported = client.post(
        "/api/v1/system/import",
        json={"payload": {"tables": {}}},
    )
    assert imported.status_code == 200
    assert imported.json()["success"] is True


def test_development_without_token_still_rejects(
    client_no_token: TestClient,
) -> None:
    response = client_no_token.post(
        "/api/v1/system/reset",
        json={"confirm": "RESET_ALL_DATA"},
    )
    _assert_unauthorized(response)
    assert client_no_token.get("/health").status_code == 200


def test_missing_and_wrong_token_same_message(client) -> None:
    missing = client.post("/api/v1/system/reset", json={"confirm": "RESET_ALL_DATA"})
    wrong = client.post(
        "/api/v1/system/reset",
        json={"confirm": "RESET_ALL_DATA"},
        headers=_auth_header("wrong-token-value-xxxx"),
    )
    assert missing.status_code == wrong.status_code == 401
    assert missing.json()["message"] == wrong.json()["message"] == UNAUTHORIZED_MESSAGE


@pytest.mark.parametrize("app_env", ["production", "prod"])
def test_production_missing_token_refuses_start(
    monkeypatch: pytest.MonkeyPatch,
    app_env: str,
) -> None:
    monkeypatch.setenv("APP_ENV", app_env)
    monkeypatch.setenv("FWMS_ADMIN_TOKEN", "")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://produser:prodpass@dbhost:5432/fwms",
    )
    get_settings.cache_clear()
    from app.main import create_app

    with pytest.raises(RuntimeError, match="FWMS_ADMIN_TOKEN"):
        with TestClient(create_app()):
            pass
    get_settings.cache_clear()


@pytest.mark.parametrize(
    "weak",
    [
        "admin",
        "password",
        "fwms",
        "short",
        "replace-me-with-output-of-secrets-token-urlsafe-32",
    ],
)
def test_production_weak_token_refuses_start(
    monkeypatch: pytest.MonkeyPatch,
    weak: str,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FWMS_ADMIN_TOKEN", weak)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://produser:prodpass@dbhost:5432/fwms",
    )
    get_settings.cache_clear()
    from app.main import create_app

    with pytest.raises(RuntimeError, match="FWMS_ADMIN_TOKEN"):
        with TestClient(create_app()):
            pass
    get_settings.cache_clear()


def test_token_not_in_logs(leak_client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("DEBUG")
    leak_client.post(
        "/api/v1/system/reset",
        json={"confirm": "RESET_ALL_DATA"},
        headers=_auth_header("wrong-token-value-xxxx"),
    )
    leak_client.post("/api/v1/system/reset", json={"confirm": "RESET_ALL_DATA"})
    leak_client.post(
        "/api/v1/system/reset",
        json={"confirm": "RESET_ALL_DATA"},
        headers=_auth_header(LEAK_PROBE_TOKEN),
    )
    assert LEAK_PROBE_TOKEN not in caplog.text
    assert "wrong-token-value-xxxx" not in caplog.text


def test_require_admin_does_not_log_token(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("DEBUG")
    scope = {
        "type": "http",
        "asgi": {"spec_version": "2.3", "version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/system/reset",
        "raw_path": b"/api/v1/system/reset",
        "query_string": b"",
        "headers": [(b"authorization", b"Bearer not-the-real-token-xxx")],
        "client": ("127.0.0.1", 123),
        "server": ("test", 80),
    }
    request = Request(scope)
    with pytest.raises(Exception):
        require_admin(request)
    assert "not-the-real-token-xxx" not in caplog.text


def test_ordinary_endpoints_do_not_require_admin(client: TestClient) -> None:
    from app.api.deps import get_department_service
    from app.schemas.departments import DepartmentListResponse

    class FakeDepartmentService:
        def list_departments(self, *, skip: int, limit: int, q: str | None = None):
            return DepartmentListResponse(items=[], total=0, skip=skip, limit=limit)

    client.app.dependency_overrides[get_department_service] = (
        lambda: FakeDepartmentService()
    )
    health = client.get("/health")
    departments = client.get("/api/v1/departments")
    assert health.status_code == 200
    assert departments.status_code == 200
    assert departments.json()["items"] == []


def test_token_not_hardcoded_in_application_source() -> None:
    deny_snippets = (
        "replace-me-with-output-of-secrets-token-urlsafe-32",
        VALID_ADMIN_TOKEN,
        LEAK_PROBE_TOKEN,
    )
    skip_names = {"security.py"}  # deny-list of insecure example strings
    roots = [
        REPO_ROOT / "backend" / "app",
        REPO_ROOT / "frontend" / "src",
    ]
    for root in roots:
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix not in {".py", ".ts", ".tsx", ".js"}:
                continue
            if path.name in skip_names:
                continue
            text = path.read_text(encoding="utf-8")
            for snippet in deny_snippets:
                assert snippet not in text, f"{path} embeds {snippet!r}"


def test_env_example_uses_rejected_placeholder() -> None:
    example = (REPO_ROOT / "miscellaneous" / ".env.example").read_text(encoding="utf-8")
    assert "FWMS_ADMIN_TOKEN=" in example
    assert "replace-me-with-output-of-secrets-token-urlsafe-32" in example
