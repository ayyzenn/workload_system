"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated
from urllib.parse import unquote, urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from app.core.constants import MAX_UPLOAD_BYTES

BACKEND_DIR = Path(__file__).resolve().parents[2]

_DEFAULT_DATABASE_USER = "fwms"
_DEFAULT_DATABASE_PASSWORD = "fwms"
_DEFAULT_DATABASE_NAME = "fwms"
_DEFAULT_DATABASE_URL = (
    f"postgresql+psycopg://{_DEFAULT_DATABASE_USER}:{_DEFAULT_DATABASE_PASSWORD}"
    f"@localhost:5432/{_DEFAULT_DATABASE_NAME}"
)

# Known development/default passwords that must never be accepted in production.
_INSECURE_DATABASE_PASSWORDS = frozenset(
    {
        _DEFAULT_DATABASE_PASSWORD,
        "admin",
        "password",
        "postgres",
        "secret",
        "changeme",
        "root",
        "pass",
        "password123",
        "admin123",
        "replace-me-with-a-strong-db-password",
    }
)


class Settings(BaseSettings):
    """Central configuration for the FastAPI application."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(default="FWMS", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    api_prefix: str = Field(default="/api/v1", alias="API_PREFIX")
    database_url: str = Field(
        default=_DEFAULT_DATABASE_URL,
        alias="DATABASE_URL",
    )
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:8085",
            "http://127.0.0.1:8085",
        ],
        alias="CORS_ORIGINS",
    )
    max_upload_bytes: int = Field(
        default=MAX_UPLOAD_BYTES,
        alias="MAX_UPLOAD_BYTES",
        gt=0,
    )
    fwms_admin_token: str | None = Field(
        default=None,
        alias="FWMS_ADMIN_TOKEN",
    )
    # Sign-in for the web UI. Development falls back to admin / admin@123 when
    # the password is unset; production refuses to start without a strong one.
    fwms_login_username: str = Field(default="admin", alias="FWMS_LOGIN_USERNAME")
    fwms_login_password: str | None = Field(default=None, alias="FWMS_LOGIN_PASSWORD")
    # Root folder for server-side Settings / Preferences JSON backups.
    # Unset → <repo>/miscellaneous/storage/backup (see app.utils.backup_storage).
    fwms_backup_dir: str | None = Field(
        default=None,
        alias="FWMS_BACKUP_DIR",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("cors_origins")
    @classmethod
    def reject_cors_wildcard(cls, value: list[str]) -> list[str]:
        # Credentials are always enabled; browsers reject * + credentials.
        if any(origin.strip() == "*" for origin in value):
            raise ValueError(
                "CORS_ORIGINS must not include '*' when credentialed CORS is used"
            )
        return value

    @field_validator("fwms_admin_token", mode="before")
    @classmethod
    def empty_admin_token_to_none(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        if isinstance(value, str):
            return value.strip()
        return value

    @property
    def is_development(self) -> bool:
        return self.app_env.lower() in {"development", "dev", "local"}

    @property
    def uses_default_database_url(self) -> bool:
        return self.database_url == _DEFAULT_DATABASE_URL


def database_url_parts(
    url: str | None,
) -> tuple[str | None, str | None, str | None]:
    """Return (user, password, database) from DATABASE_URL. Never log the URL."""
    if url is None or not str(url).strip():
        return None, None, None
    parsed = urlparse(str(url).strip())
    user = unquote(parsed.username) if parsed.username else None
    if parsed.password is None:
        password = None
    else:
        decoded = unquote(parsed.password)
        password = decoded if decoded else None
    database = unquote(parsed.path.lstrip("/")) if parsed.path else None
    if database == "":
        database = None
    return user, password, database


def is_insecure_database_password(password: str | None) -> bool:
    """True when the password is missing or a known development/default value."""
    if password is None:
        return True
    candidate = password.strip()
    if not candidate:
        return True
    if candidate.casefold() in _INSECURE_DATABASE_PASSWORDS:
        return True
    if candidate.lower().startswith("replace-me"):
        return True
    return False


def assert_production_database_credentials(settings: Settings | None = None) -> None:
    """Refuse to boot outside development with missing or default DB credentials.

    Does not include credential values in the exception message.
    """
    cfg = settings if settings is not None else get_settings()
    if cfg.is_development:
        return
    user, password, database = database_url_parts(cfg.database_url)
    if user is None:
        raise RuntimeError(
            "Refusing to start: DATABASE_URL is missing a database username. "
            "Set POSTGRES_USER and DATABASE_URL explicitly; production has no "
            "default database credentials."
        )
    if password is None or is_insecure_database_password(password):
        raise RuntimeError(
            "Refusing to start: DATABASE_URL is missing a password or uses a "
            "default/weak development password. Set POSTGRES_PASSWORD to a "
            "non-default secret; production has no default database credentials."
        )
    if database is None:
        raise RuntimeError(
            "Refusing to start: DATABASE_URL is missing a database name. "
            "Set POSTGRES_DB and DATABASE_URL explicitly."
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
