"""Application and database configuration loaded via pydantic-settings."""

from __future__ import annotations

import os
from typing import Any, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application and database settings sourced from environment and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "LastArcToolKit"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    app_debug: bool = False
    fastapi_env: str | None = None

    lastarc_database_url: str | None = None
    lastarc_db_pool_size: int = 5
    lastarc_db_max_overflow: int = 10
    lastarc_db_pool_timeout: float = 30.0
    lastarc_db_pool_recycle: int = 1800
    lastarc_db_pool_pre_ping: bool = True
    lastarc_db_pool_use_lifo: bool = False
    lastarc_db_echo_pool: bool | Literal["debug"] = False
    lastarc_db_use_null_pool: bool = False
    lastarc_db_disable_prepared_statements: bool = False
    lastarc_db_statement_timeout_ms: int = 30_000
    lastarc_db_idle_in_transaction_timeout_ms: int = 30_000

    lastarc_query_cache_enabled: bool = True
    lastarc_query_cache_max_entries: int = 512
    lastarc_query_cache_max_bytes: int = 32 * 1024 * 1024
    lastarc_query_cache_ttl_seconds: float = 300.0
    lastarc_fingerprint_cache_ttl_seconds: float = 5.0
    lastarc_redis_url: str | None = None
    lastarc_redis_key_prefix: str = "lastarc"
    lastarc_redis_admission_min_hits: int = 2
    lastarc_redis_socket_timeout_seconds: float = 0.5

    @field_validator(
        "lastarc_db_statement_timeout_ms",
        "lastarc_db_idle_in_transaction_timeout_ms",
        mode="after",
    )
    @classmethod
    def _validate_non_negative_timeout(cls, value: int) -> int:
        if value < 0:
            raise ValueError("Database timeout values must be >= 0 milliseconds.")
        return value

    @field_validator("lastarc_query_cache_max_entries", mode="after")
    @classmethod
    def _validate_query_cache_max_entries(cls, value: int) -> int:
        if value < 1:
            raise ValueError("Query cache max_entries must be >= 1.")
        return value

    @field_validator("lastarc_query_cache_max_bytes", mode="after")
    @classmethod
    def _validate_query_cache_max_bytes(cls, value: int) -> int:
        if value < 1024:
            raise ValueError("Query cache max_bytes must be >= 1024 bytes.")
        return value

    @field_validator(
        "lastarc_query_cache_ttl_seconds",
        "lastarc_fingerprint_cache_ttl_seconds",
        mode="after",
    )
    @classmethod
    def _validate_non_negative_cache_ttl(cls, value: float) -> float:
        if value < 0:
            raise ValueError("Cache TTL values must be >= 0 seconds.")
        return value

    @field_validator("lastarc_redis_admission_min_hits", mode="after")
    @classmethod
    def _validate_redis_admission_min_hits(cls, value: int) -> int:
        if value < 1:
            raise ValueError("Redis admission min_hits must be >= 1.")
        return value

    @field_validator("lastarc_redis_socket_timeout_seconds", mode="after")
    @classmethod
    def _validate_redis_socket_timeout(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("Redis socket timeout must be > 0 seconds.")
        return value

    @field_validator("lastarc_database_url", "lastarc_redis_url", mode="before")
    @classmethod
    def _normalize_optional_url(cls, value: Any) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return str(value)

    @field_validator("lastarc_db_echo_pool", mode="before")
    @classmethod
    def _parse_echo_pool(cls, value: Any) -> bool | Literal["debug"]:
        if value is None:
            return False
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if not normalized:
                return False
            if normalized == "debug":
                return "debug"
            if normalized in {"1", "true", "yes", "on"}:
                return True
            if normalized in {"0", "false", "no", "off"}:
                return False
        return value

    @property
    def is_debug(self) -> bool:
        """Return True when running in debug or development mode."""

        if self.app_debug:
            return True
        active_env = (self.fastapi_env or os.getenv(
            "FASTAPI_ENV", "")).strip().lower()
        return active_env in {"development", "dev", "debug"}


def get_settings() -> Settings:
    """Instantiate and return the application settings."""

    return Settings()


settings = get_settings()

__all__ = ["Settings", "get_settings", "settings"]
