from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://radar:radar@localhost:5432/radar"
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

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
