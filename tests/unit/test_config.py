"""Unit tests for application configuration and package imports."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from linkedin_scheduler.config import Settings
from linkedin_scheduler.main import app, create_app


def _valid_production_kwargs() -> dict[str, object]:
    return {
        "app_env": "production",
        "database_url": "postgresql+psycopg://app:dbpass@db:5432/linkedin_scheduler",
        "token_encryption_key": "dGVzdC1mZXJuZXQta2V5LTMwLWJ5dGVzLTAwMDAwMDA=",
        "linkedin_client_id": "client-id-123",
        "linkedin_client_secret": "client-secret-456",
        "linkedin_redirect_uri": "https://api.example.com/api/v1/auth/linkedin/callback",
        "linkedin_version": "202501",
        "operator_api_key": "operator-key-789",
        "cors_origins": ["https://app.example.com"],
    }


def test_app_import_and_factory() -> None:
    assert app.title == "LinkedIn Scheduled Publishing API"
    custom = create_app(Settings(app_env="test", _env_file=None))
    assert custom.state.settings.app_env == "test"


def test_development_defaults_allow_local_startup() -> None:
    cfg = Settings(_env_file=None)
    assert cfg.app_env == "development"
    assert cfg.api_v1_prefix == "/api/v1"
    assert cfg.default_schedule_lead_seconds == 120
    assert cfg.min_schedule_lead_seconds == 30


def test_api_prefix_normalization() -> None:
    cfg = Settings(api_v1_prefix="api/v1/", _env_file=None)
    assert cfg.api_v1_prefix == "/api/v1"


def test_database_url_normalizes_postgresql_scheme() -> None:
    cfg1 = Settings(database_url="postgresql://user:pass@localhost:5433/devdb", _env_file=None)
    cfg2 = Settings(database_url="postgres://user:pass@localhost:5433/devdb", _env_file=None)
    assert cfg1.database_url == "postgresql+psycopg://user:pass@localhost:5433/devdb"
    assert cfg2.database_url == "postgresql+psycopg://user:pass@localhost:5433/devdb"


def test_cors_origins_parses_csv_and_json() -> None:
    csv_cfg = Settings(cors_origins="http://localhost:3000, https://app.example.com", _env_file=None)
    json_cfg = Settings(cors_origins='["http://localhost:3000"]', _env_file=None)
    assert csv_cfg.cors_origins == ["http://localhost:3000", "https://app.example.com"]
    assert json_cfg.cors_origins == ["http://localhost:3000"]


@pytest.mark.parametrize("bad_version", ["2025", "202513", "202500", "abcdef"])
def test_invalid_linkedin_version_rejected(bad_version: str) -> None:
    with pytest.raises(ValidationError, match="linkedin_version"):
        Settings(linkedin_version=bad_version, _env_file=None)


def test_default_lead_must_not_be_less_than_min_lead() -> None:
    with pytest.raises(ValidationError, match="default_schedule_lead_seconds"):
        Settings(
            default_schedule_lead_seconds=10,
            min_schedule_lead_seconds=30,
            _env_file=None,
        )


def test_production_accepts_complete_valid_config() -> None:
    cfg = Settings(**_valid_production_kwargs(), _env_file=None)
    assert cfg.app_env == "production"


@pytest.mark.parametrize(
    "field_name",
    [
        "database_url",
        "token_encryption_key",
        "linkedin_client_id",
        "linkedin_client_secret",
        "linkedin_redirect_uri",
        "operator_api_key",
    ],
)
def test_production_rejects_missing_or_placeholder_secrets(field_name: str) -> None:
    kwargs = _valid_production_kwargs()
    kwargs[field_name] = ""
    with pytest.raises(ValidationError, match=field_name):
        Settings(**kwargs, _env_file=None)

    kwargs[field_name] = f"REPLACE_WITH_{field_name.upper()}"
    with pytest.raises(ValidationError, match=field_name):
        Settings(**kwargs, _env_file=None)


def test_production_requires_https_redirect_uri() -> None:
    kwargs = _valid_production_kwargs()
    kwargs["linkedin_redirect_uri"] = "http://localhost:8000/api/v1/auth/linkedin/callback"
    with pytest.raises(ValidationError, match="HTTPS"):
        Settings(**kwargs, _env_file=None)


def test_production_rejects_wildcard_cors() -> None:
    kwargs = _valid_production_kwargs()
    kwargs["cors_origins"] = ["*"]
    with pytest.raises(ValidationError, match="wildcard"):
        Settings(**kwargs, _env_file=None)
