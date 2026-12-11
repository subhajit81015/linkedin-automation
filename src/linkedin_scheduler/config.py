"""Application configuration and startup validation."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_PLACEHOLDER_PREFIX = "REPLACE_WITH_"
_LINKEDIN_VERSION_PATTERN = re.compile(r"^\d{6}$")


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "LinkedIn Scheduled Publishing API"
    app_env: Literal["development", "test", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = Field(default=8000, ge=1, le=65535)
    api_v1_prefix: str = "/api/v1"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/linkedin_scheduler"
    )
    token_encryption_key: str = ""

    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""
    linkedin_redirect_uri: str = "http://localhost:8000/api/v1/auth/linkedin/callback"
    linkedin_version: str = "202501"

    default_schedule_lead_seconds: int = Field(default=120, ge=0)
    min_schedule_lead_seconds: int = Field(default=30, ge=0)
    max_publish_attempts: int = Field(default=5, ge=1, le=20)

    operator_api_key: str = ""

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [item.strip() for item in stripped.split(",") if item.strip()]
        if isinstance(value, (list, tuple)):
            return [str(item).strip() for item in value if str(item).strip()]
        return list(value)

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        cleaned = value.strip()
        if cleaned.startswith("postgres://"):
            return "postgresql+psycopg://" + cleaned[len("postgres://") :]
        if cleaned.startswith("postgresql://"):
            return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
        return cleaned

    @field_validator("api_v1_prefix")
    @classmethod
    def _normalize_prefix(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            cleaned = f"/{cleaned}"
        return cleaned.rstrip("/") or "/api/v1"

    @field_validator("linkedin_version")
    @classmethod
    def _validate_linkedin_version(cls, value: str) -> str:
        cleaned = value.strip()
        if not _LINKEDIN_VERSION_PATTERN.match(cleaned):
            raise ValueError("linkedin_version must use YYYYMM format")
        month = int(cleaned[4:6])
        if month < 1 or month > 12:
            raise ValueError("linkedin_version month must be between 01 and 12")
        return cleaned

    @model_validator(mode="after")
    def _validate_cross_field_rules(self) -> "Settings":
        if self.default_schedule_lead_seconds < self.min_schedule_lead_seconds:
            raise ValueError(
                "default_schedule_lead_seconds must be >= min_schedule_lead_seconds"
            )

        if self.app_env == "production":
            required_fields = {
                "database_url": self.database_url,
                "token_encryption_key": self.token_encryption_key,
                "linkedin_client_id": self.linkedin_client_id,
                "linkedin_client_secret": self.linkedin_client_secret,
                "linkedin_redirect_uri": self.linkedin_redirect_uri,
                "operator_api_key": self.operator_api_key,
            }
            for name, raw in required_fields.items():
                val = raw.strip()
                if not val or val.startswith(_PLACEHOLDER_PREFIX):
                    raise ValueError(
                        f"{name} must be explicitly configured with a non-placeholder value in production"
                    )

            if not self.linkedin_redirect_uri.startswith("https://"):
                raise ValueError(
                    "linkedin_redirect_uri must use HTTPS in production"
                )

            if "*" in self.cors_origins:
                raise ValueError(
                    "cors_origins must not contain wildcard '*' in production"
                )

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
