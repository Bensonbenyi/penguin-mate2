from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    BACKEND_PORT: int
    CORS_ORIGINS: str
    ZHIPU_MODEL: str
    ZHIPU_API_KEY: str | None = None
    DASHSCOPE_API_KEY: str | None = None
    EMBEDDING_MODEL: str = "text-embedding-v4"
    CHROMA_PERSIST_DIR: str = "data/chroma"
    CHROMA_COLLECTION: str = "knowledge_base"
    PRESET_DATA_FILE: str = "data/preset/contest_info.csv"
    RAG_PREFILTER_TOP_K: int = 1
    RAG_PREFILTER_THRESHOLD: float = 0.4
    RAG_RETRIEVAL_TOP_K: int = 3
    RAG_CONFIDENCE_MEDIUM_THRESHOLD: float = 0.5
    RAG_CONFIDENCE_HIGH_THRESHOLD: float = 0.75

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

    @field_validator("EMBEDDING_MODEL", "CHROMA_PERSIST_DIR", "CHROMA_COLLECTION", "PRESET_DATA_FILE")
    @classmethod
    def validate_non_empty_string(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value cannot be empty")
        return value

    @field_validator("ZHIPU_API_KEY", "DASHSCOPE_API_KEY")
    @classmethod
    def normalize_optional_string(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("RAG_PREFILTER_TOP_K", "RAG_RETRIEVAL_TOP_K")
    @classmethod
    def validate_positive_int(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("value must be greater than 0")
        return value

    @field_validator("RAG_PREFILTER_THRESHOLD", "RAG_CONFIDENCE_MEDIUM_THRESHOLD", "RAG_CONFIDENCE_HIGH_THRESHOLD")
    @classmethod
    def validate_threshold(cls, value: float) -> float:
        if value < 0 or value > 1:
            raise ValueError("threshold must be between 0 and 1")
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_confidence_thresholds(self) -> "Settings":
        if self.RAG_CONFIDENCE_MEDIUM_THRESHOLD > self.RAG_CONFIDENCE_HIGH_THRESHOLD:
            raise ValueError("RAG_CONFIDENCE_MEDIUM_THRESHOLD cannot be greater than RAG_CONFIDENCE_HIGH_THRESHOLD")
        return self

    @property
    def backend_root(self) -> Path:
        return Path(__file__).resolve().parent.parent

    @property
    def chroma_persist_path(self) -> Path:
        return self._resolve_path(self.CHROMA_PERSIST_DIR)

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
