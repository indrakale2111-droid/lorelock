"""Application configuration loaded safely from environment variables and .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE_PATH = Path(".env")


class Settings(BaseSettings):
    """Typed runtime settings for the LoreLock FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "LoreLock Backend"
    app_version: str = "1.0.0"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    port: int = 8080

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_temperature: float = 0.4
    allow_offline_llm_fallback: bool = True

    max_repair_attempts: int = 2
    session_ttl_minutes: int = 30
    max_in_memory_sessions: int = 100

    @property
    def has_real_gemini_key(self) -> bool:
        """Return True iff GEMINI_API_KEY is non-empty and not the template placeholder."""
        cleaned = self.gemini_api_key.strip()
        return bool(cleaned and cleaned != "your_gemini_api_key_here")


@lru_cache(maxsize=4)
def _load_settings(env_mtime_ns: int | None) -> Settings:
    """Cached Settings loader keyed by .env modification time."""
    del env_mtime_ns
    return Settings()


def get_settings() -> Settings:
    """Return Settings, automatically hot-reloading whenever .env is saved."""
    try:
        mtime_ns: int | None = _ENV_FILE_PATH.stat().st_mtime_ns
    except OSError:
        mtime_ns = None
    return _load_settings(mtime_ns)


get_settings.cache_clear = _load_settings.cache_clear  # type: ignore[attr-defined]
