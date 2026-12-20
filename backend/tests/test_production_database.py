"""SEC-02: production must not use default PostgreSQL credentials."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import (
    assert_production_database_credentials,
    database_url_parts,
    get_settings,
    is_insecure_database_password,
)
from tests.conftest import VALID_ADMIN_TOKEN, _patch_lifespan

EXPLICIT_DB_URL = "postgresql+psycopg://produser:prodpass@dbhost:5432/fwms"
DOCKER_DEFAULT_DB_URL = "postgresql+psycopg://fwms:fwms@db:5432/fwms"
LOCAL_DEFAULT_DB_URL = "postgresql+psycopg://fwms:fwms@localhost:5432/fwms"
LEAK_PROBE_PASSWORD = "sec02-db-password-leak-probe"


def _production_env(
    monkeypatch: pytest.MonkeyPatch,
    *,
    database_url: str,
    admin_token: str = VALID_ADMIN_TOKEN,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FWMS_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("FWMS_LOGIN_PASSWORD", "unit-test-login-password-value")
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()


def test_production_missing_username_refuses_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _production_env(
        monkeypatch,
        database_url="postgresql+psycopg://:NotDefaultPass99@dbhost:5432/fwms",
    )
    from app.main import create_app

    with pytest.raises(RuntimeError, match="username"):
        with TestClient(create_app()):
            pass


def test_production_missing_password_refuses_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _production_env(
        monkeypatch,
        database_url="postgresql+psycopg://produser@dbhost:5432/fwms",
    )
    from app.main import create_app

    with pytest.raises(RuntimeError, match="password"):
        with TestClient(create_app()):
            pass


def test_production_empty_password_refuses_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _production_env(
        monkeypatch,
        database_url="postgresql+psycopg://produser:@dbhost:5432/fwms",
    )
    from app.main import create_app

    with pytest.raises(RuntimeError, match="password"):
        with TestClient(create_app()):
            pass


@pytest.mark.parametrize(
    "url",
    [
        DOCKER_DEFAULT_DB_URL,
        LOCAL_DEFAULT_DB_URL,
        "postgresql+psycopg://produser:fwms@dbhost:5432/fwms",
        "postgresql+psycopg://produser:admin@dbhost:5432/fwms",
        "postgresql+psycopg://produser:password@dbhost:5432/fwms",
        "postgresql+psycopg://fwms:admin@db:5432/fwms",
    ],
)
def test_production_default_or_weak_password_refuses_start(
    monkeypatch: pytest.MonkeyPatch,
    url: str,
) -> None:
    _production_env(monkeypatch, database_url=url)
    from app.main import create_app

    with pytest.raises(RuntimeError, match="password"):
        with TestClient(create_app()):
            pass


def test_production_explicit_credentials_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _production_env(monkeypatch, database_url=EXPLICIT_DB_URL)
    _patch_lifespan(monkeypatch)
    from app.main import create_app

    with TestClient(create_app()) as client:
        assert client.get("/health").status_code == 200


def test_development_accepts_default_database_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", LOCAL_DEFAULT_DB_URL)
    monkeypatch.setenv("FWMS_ADMIN_TOKEN", "")
    get_settings.cache_clear()
    _patch_lifespan(monkeypatch)
    from app.main import create_app

    with TestClient(create_app()) as client:
        assert client.get("/health").status_code == 200


def test_production_error_does_not_leak_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _production_env(
        monkeypatch,
        database_url=(
            f"postgresql+psycopg://:{LEAK_PROBE_PASSWORD}@dbhost:5432/fwms"
        ),
    )
    with pytest.raises(RuntimeError) as excinfo:
        assert_production_database_credentials()
    message = str(excinfo.value)
    assert LEAK_PROBE_PASSWORD not in message
    assert "username" in message


def test_database_url_parts_does_not_require_logging() -> None:
    user, password, database = database_url_parts(DOCKER_DEFAULT_DB_URL)
    assert user == "fwms"
    assert password == "fwms"
    assert database == "fwms"


def test_insecure_password_detection() -> None:
    assert is_insecure_database_password("fwms")
    assert is_insecure_database_password("admin")
    assert is_insecure_database_password("password")
    assert is_insecure_database_password("replace-me-with-a-strong-db-password")
    assert not is_insecure_database_password("prodpass")
