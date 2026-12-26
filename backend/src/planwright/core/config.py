"""The single source of runtime configuration: environment variables or backend/.env."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class ProviderDefaults:
    reader_model: str
    planner_model: str
    embedding_model: str
    parallel_calls: int
    context_tokens: int
    max_output_tokens: int
    # Text per call when every section is read. A batch always holds at least one section.
    batch_max_chars: int
    # Section text given to the planner. Beyond this, the least affected are left out and reported.
    analysis_max_chars: int
    # File paths and names given to the planner when a code folder is connected.
    code_max_chars: int


# Runs inside Planwright instead of at the provider.
LOCAL_EMBEDDING_MODEL = "nomic-ai/nomic-embed-text-v1.5-Q"

PROVIDER_DEFAULTS = {
    "ollama": ProviderDefaults(
        reader_model="qwen2.5:3b",
        planner_model="qwen2.5:3b",
        embedding_model="nomic-embed-text",
        parallel_calls=4,
        context_tokens=16_384,
        max_output_tokens=3_500,
        # One section per call. In larger batches qwen2.5:3b skips or misjudges most of them.
        batch_max_chars=1,
        analysis_max_chars=28_000,
        code_max_chars=6_000,
    ),
    "openrouter": ProviderDefaults(
        reader_model="anthropic/claude-haiku-5.5",
        planner_model="anthropic/claude-sonnet-5.6",
        embedding_model=LOCAL_EMBEDDING_MODEL,
        parallel_calls=4,
        context_tokens=1_000_000,
        max_output_tokens=24_000,
        batch_max_chars=24_000,
        analysis_max_chars=240_000,
        code_max_chars=60_000,
    ),
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PLANWRIGHT_", env_file=BACKEND_DIR / ".env", extra="ignore", populate_by_name=True
    )

    data_dir: Path = BACKEND_DIR.parent / "data"
    frontend_dist: Path = BACKEND_DIR.parent / "frontend" / "dist"
    # Set in the container image, where 127.0.0.1 would be out of reach.
    host: str = "127.0.0.1"
    port: int = 8010
    # A hosted copy only: the name in its public address, and the password for everything but the home page.
    public_host: str = ""
    password: SecretStr = SecretStr("")

    # ollama runs on this computer with StudyChat's models. openrouter is a hosted service.
    model_provider: Literal["ollama", "openrouter"] = "ollama"
    ollama_url: str = "http://127.0.0.1:11434"
    openrouter_api_key: SecretStr = Field(default=SecretStr(""), validation_alias="OPENROUTER_API_KEY")
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    # Empty means the provider's default from PROVIDER_DEFAULTS.
    reader_model: str = ""
    planner_model: str = ""
    embedding_model: str = ""
    # OpenRouter only. Checks sections instead of the reader model, which takes over if none is available.
    decision_models: str = ""
    # OpenRouter only. "off" makes slow free models usable; empty leaves it to the model.
    reasoning_effort: Literal["", "off", "low", "medium", "high"] = ""
    model_timeout_seconds: int = 300

    # Empty keeps embeddings in SQLite. A hosted copy can use a Qdrant vector database instead.
    qdrant_url: str = ""
    qdrant_api_key: SecretStr = SecretStr("")
    # Holds the small models that run inside Planwright: search embeddings and reordering.
    local_models_dir: Path = BACKEND_DIR.parent / ".local" / "search-models"

    max_upload_mb: int = 20
    section_max_chars: int = 4_000

    @property
    def db_path(self) -> Path:
        return self.data_dir / "planwright.db"

    @property
    def limits(self) -> "ProviderDefaults":
        return PROVIDER_DEFAULTS[self.model_provider]

    @model_validator(mode="after")
    def _protect_public_copy(self) -> Self:
        if self.public_host and not self.password.get_secret_value():
            raise ValueError("PLANWRIGHT_PUBLIC_HOST needs a PLANWRIGHT_PASSWORD")
        return self

    @model_validator(mode="after")
    def _use_provider_models(self) -> Self:
        self.reader_model = self.reader_model or self.limits.reader_model
        self.planner_model = self.planner_model or self.limits.planner_model
        self.embedding_model = self.embedding_model or self.limits.embedding_model
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
