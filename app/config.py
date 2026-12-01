"""Runtime configuration for LinkPulse.

Every value is supplied through the environment so the same image can run in
Compose, in Kubernetes and in the Jenkins test stage without modification.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


def _flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return int(raw)


@dataclass(frozen=True)
class Settings:
    """Immutable view of the process environment."""

    database_url: str
    app_version: str
    git_sha: str
    build_date: str
    base_url: str
    log_level: str
    log_format: str
    auto_migrate: bool
    ip_hash_salt: str
    pool_min_size: int
    pool_max_size: int
    slug_length: int

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            database_url=os.environ.get(
                "DATABASE_URL",
                "postgresql://linkpulse:linkpulse@127.0.0.1:5432/linkpulse",
            ),
            app_version=os.environ.get("APP_VERSION", "1.0.0"),
            git_sha=os.environ.get("GIT_SHA", "local"),
            build_date=os.environ.get("BUILD_DATE", "unknown"),
            base_url=os.environ.get("BASE_URL", "http://127.0.0.1:8090").rstrip("/"),
            log_level=os.environ.get("LOG_LEVEL", "INFO").upper(),
            log_format=os.environ.get("LOG_FORMAT", "json").lower(),
            auto_migrate=_flag("AUTO_MIGRATE", True),
            ip_hash_salt=os.environ.get("IP_HASH_SALT", "development-only-salt"),
            pool_min_size=_int("DB_POOL_MIN", 1),
            pool_max_size=_int("DB_POOL_MAX", 8),
            slug_length=_int("SLUG_LENGTH", 7),
        )
