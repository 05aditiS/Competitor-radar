from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://radar:radar@localhost:5433/radar"
    test_database_url: str | None = None
    request_timeout_seconds: float = 20
    scraper_user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
    log_level: str = "INFO"
    semantic_change_threshold: float = 0.94
    min_new_content_chars: int = 200
    classifier_min_confidence: float = 0.5
    scheduler_enabled: bool = False
    scrape_interval_minutes: int = 360
    llm_enabled: bool = True
    ollama_host: str = "http://localhost:11434"
    llm_model: str = "llama3.2"
    llm_timeout_seconds: float = 120
    llm_max_attempts: int = 3
    llm_temperature: float = 0.2
    notion_token: str = ""
    notion_database_id: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    digest_to: str = ""
    digest_frequency: str = "daily"
    digest_min_impact: int = 1
    api_key: str = ""
    auth_mode: Literal["all", "writes"] = "all"
    cors_origins: str = "http://localhost:5173"
    public_base_url: str = "http://localhost:8000"
    frontend_dist: Path = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    fastembed_cache_dir: Path = Path.home() / ".cache" / "fastembed"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
