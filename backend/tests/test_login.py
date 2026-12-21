"""Web UI sign-in checked against FWMS_LOGIN_USERNAME / FWMS_LOGIN_PASSWORD."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.security import (
    DEV_LOGIN_PASSWORD,
    assert_production_login_password,
    configured_login_password,
)

STRONG = "Correct-Horse-Battery-9"


def _settings(**env: str | None) -> Settings:
    values = {"APP_ENV": "development", **env}
    return Settings(**{k: v for k, v in values.items() if v is not None})


@pytest.fixture
def login_client(client, monkeypatch: pytest.MonkeyPatch):
    from app.core.config import get_settings

    monkeypatch.setenv("FWMS_LOGIN_USERNAME", "chair")
    monkeypatch.setenv("FWMS_LOGIN_PASSWORD", STRONG)
    get_settings.cache_clear()
    return client


def test_login_accepts_configured_credentials(login_client) -> None:
    res = login_client.post("/api/v1/auth/login", json={"username": "chair", "password": STRONG})
    assert res.status_code == 200
    assert res.json() == {"success": True}


@pytest.mark.parametrize(
    ("username", "password"),
    [("chair", "wrong-password"), ("admin", STRONG), ("admin", DEV_LOGIN_PASSWORD), ("", "")],
)
def test_login_rejects_wrong_credentials(login_client, username: str, password: str) -> None:
    res = login_client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 401
    assert STRONG not in res.text


def test_development_falls_back_to_dev_password() -> None:
    cfg = _settings(FWMS_LOGIN_PASSWORD="")
    assert configured_login_password(cfg) == DEV_LOGIN_PASSWORD


def test_production_has_no_fallback_password() -> None:
    cfg = _settings(APP_ENV="production", FWMS_LOGIN_PASSWORD="")
    assert configured_login_password(cfg) is None


@pytest.mark.parametrize(
    "password",
    ["", "short", "password123", "replace-me-with-a-strong-password"],
)
def test_production_refuses_weak_login_password(password: str) -> None:
    cfg = _settings(APP_ENV="production", FWMS_LOGIN_PASSWORD=password)
    with pytest.raises(RuntimeError, match="FWMS_LOGIN_PASSWORD"):
        assert_production_login_password(cfg)


def test_production_accepts_admin_at_123_when_set_explicitly() -> None:
    cfg = _settings(APP_ENV="production", FWMS_LOGIN_PASSWORD=DEV_LOGIN_PASSWORD)
    assert_production_login_password(cfg)
    assert configured_login_password(cfg) == DEV_LOGIN_PASSWORD


def test_production_accepts_strong_login_password() -> None:
    cfg = _settings(APP_ENV="production", FWMS_LOGIN_PASSWORD=STRONG)
    assert_production_login_password(cfg)
    assert configured_login_password(cfg) == STRONG


def test_password_not_in_frontend_source() -> None:
    from pathlib import Path

    src = Path(__file__).resolve().parents[2] / "frontend" / "src"
    for path in src.rglob("*.ts*"):
        assert DEV_LOGIN_PASSWORD not in path.read_text(encoding="utf-8"), path
