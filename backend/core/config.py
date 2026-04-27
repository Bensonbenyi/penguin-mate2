from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    BACKEND_PORT: int
    CORS_ORIGINS: str
    ZHIPU_MODEL: str
    ZHIPU_API_KEY: str | None = None
    SQLITE_DB_PATH: str = "data/app.db"
    PRESET_DATA_FILE: str = "data/preset/contest_info.csv"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("BACKEND_PORT")
    @classmethod
    def validate_port(cls, value: int) -> int:
        if value <= 0 or value > 65535:
            raise ValueError("BACKEND_PORT must be between 1 and 65535")
        return value

    @field_validator("CORS_ORIGINS", "ZHIPU_MODEL")
    @classmethod
    def validate_required_string(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("value cannot be empty")
        return value.strip()

    @field_validator("SQLITE_DB_PATH", "PRESET_DATA_FILE")
    @classmethod
    def validate_non_empty_string(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value cannot be empty")
        return value

    @field_validator("ZHIPU_API_KEY")
    @classmethod
    def normalize_optional_string(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def backend_root(self) -> Path:
        return Path(__file__).resolve().parent.parent

    @property
    def sqlite_db_path(self) -> Path:
        return self._resolve_path(self.SQLITE_DB_PATH)

    @property
    def preset_data_path(self) -> Path:
        return self._resolve_path(self.PRESET_DATA_FILE)

    def _resolve_path(self, raw_path: str) -> Path:
        path = Path(raw_path)
        if path.is_absolute():
            return path
        return self.backend_root / path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    try:
        settings = Settings()
    except ValidationError as exc:
        missing_fields: list[str] = []
        for error in exc.errors():
            if error.get("type") == "missing":
                loc = error.get("loc", [])
                if loc:
                    missing_fields.append(str(loc[0]))

        if missing_fields:
            missing = ", ".join(sorted(set(missing_fields)))
            raise RuntimeError(f"Missing required environment variables: {missing}") from exc

        raise RuntimeError(f"Invalid environment configuration: {exc}") from exc

    if not settings.cors_origins:
        raise RuntimeError("CORS_ORIGINS must include at least one origin")

    return settings
