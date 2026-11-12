"""Application configuration, loaded from environment / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # LLM provider (OpenAI-compatible)
    command_code_api_key: str = ""
    llm_api_key: str = ""
    llm_base_url: str = "https://api.commandcode.ai/provider/v1"
    llm_model: str = "deepseek/deepseek-v4.1-flash"
    llm_temperature: float = 0.2
    # Reasoning models count thinking tokens against this budget, so a value sized
    # only for the visible answer silently truncates mid-sentence.
    llm_max_output_tokens: int = 2500
    llm_timeout_seconds: float = 60.0
    llm_zdr: bool = False
    # "live" calls the provider; "cache" replays recorded answers so a demo works
    # offline. Cache mode is also how the test suite exercises the chat path.
    llm_mode: str = "live"
    llm_cache_dir: str = "./tests/fixtures/llm_cache"

    # Embeddings
    embedding_provider: str = "local"
    embedding_model: str = "BAAI/bge-small-en-v1.5"

    # Retrieval / indexing
    chroma_dir: str = "./vectorstore"
    collection_name: str = "privacy_knowledge"
    retrieval_top_k: int = 20
    retrieval_final_k: int = 5
    retrieval_min_score: float = 0.25
    retrieval_rrf_k: int = 60
    chunk_tokens: int = 600
    chunk_overlap: int = 100

    # Sessions / guardrails
    session_ttl_minutes: int = 60
    session_max_turns: int = 8
    session_max_count: int = 500
    rate_limit_per_minute: int = 20
    max_message_chars: int = 4000
    log_content: bool = False

    # Ops
    admin_token: str = "change-me"

    @property
    def api_key(self) -> str:
        return self.llm_api_key or self.command_code_api_key

    @property
    def provider_configured(self) -> bool:
        return bool(self.api_key)

    @property
    def chroma_path(self) -> Path:
        path = Path(self.chroma_dir)
        return path if path.is_absolute() else (ROOT_DIR / path).resolve()

    @property
    def data_dir(self) -> Path:
        return ROOT_DIR / "data"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"

    @property
    def curated_dir(self) -> Path:
        return self.data_dir / "curated"

    @property
    def manifests_dir(self) -> Path:
        return self.data_dir / "manifests"

    @property
    def sources_file(self) -> Path:
        return self.data_dir / "sources.json"

    @property
    def ingestion_manifest_file(self) -> Path:
        return self.manifests_dir / "ingestion_manifest.json"

    @property
    def fetch_report_file(self) -> Path:
        return self.manifests_dir / "fetch_report.json"

    @property
    def reports_dir(self) -> Path:
        return ROOT_DIR / "reports"

    @property
    def cache_path(self) -> Path:
        path = Path(self.llm_cache_dir)
        return path if path.is_absolute() else (ROOT_DIR / path).resolve()

    @property
    def cache_mode(self) -> bool:
        return self.llm_mode.strip().lower() == "cache"


@lru_cache
def get_settings() -> Settings:
    return Settings()
