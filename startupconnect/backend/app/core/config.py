"""Application configuration.

Every value can be overridden through environment variables or a `.env` file
(see `deploy/.env.example`). No secrets are hard-coded: the development
defaults below are deliberately insecure placeholders and the application
refuses to start in `production` mode while they are still in use.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
INSECURE_DEV_SECRET = "dev-only-insecure-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="SC_", extra="ignore")

    # --- general -----------------------------------------------------------
    app_name: str = "StartupConnect"
    environment: str = Field("development", description="development | test | production")
    # demo   -> synthetic [DEMO] schemes are visible (clearly labelled)
    # production -> only verified, non-demo schemes are visible to end users
    data_mode: str = "demo"
    frontend_origin: str = "http://localhost:5173"
    public_base_url: str = "http://localhost:5173"

    # --- database -------------------------------------------------------------
    # PostgreSQL + pgvector is the source of truth. SQLite is supported as a
    # zero-install fallback for laptops and for the automated test-suite.
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'startupconnect_dev.db').as_posix()}"

    # --- security -------------------------------------------------------------
    secret_key: str = INSECURE_DEV_SECRET
    access_token_minutes: int = 120
    email_token_hours: int = 24
    password_min_length: int = 10
    bcrypt_rounds: int = 12
    rate_limit_per_minute: int = 300          # per signed-in session (or per IP when anonymous)
    ip_rate_limit_per_minute: int = 1200      # ceiling per IP (campus NAT shares one address)
    auth_rate_limit_per_minute: int = 15
    max_upload_mb: int = 15
    require_email_verification: bool = False  # set true for the pilot

    # --- local LLM (Ollama) ---------------------------------------------------
    llm_provider: str = "ollama"  # ollama | none
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:3b"
    llm_temperature: float = 0.1
    llm_context_length: int = 4096
    llm_timeout_seconds: float = 90.0
    # Set true only if a provider that sends data off-device is configured.
    llm_is_external: bool = False

    embedding_provider: str = "ollama"  # ollama | hash
    embedding_model: str = "nomic-embed-text"
    embedding_dim: int = 768

    reranker: str = "lexical"  # lexical | cross-encoder
    cross_encoder_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # --- ingestion ------------------------------------------------------------
    crawler_user_agent: str = "StartupConnectBot/0.1 (university pilot; respects robots.txt)"
    crawler_min_delay_seconds: float = 5.0
    crawler_timeout_seconds: float = 30.0
    storage_dir: str = str(BACKEND_DIR / "storage")

    # --- notifications / email ------------------------------------------------
    smtp_host: str = ""  # empty -> emails are written to the outbox table only
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "no-reply@startupconnect.local"
    smtp_starttls: bool = True
    reminder_offsets_days: list[int] = [30, 15, 7, 3, 1]
    # Run the notification/expiry cycle inside the API process (no Celery needed)
    enable_inprocess_scheduler: bool = False
    scheduler_interval_minutes: int = 60

    # --- background jobs ------------------------------------------------------
    redis_url: str = "redis://localhost:6379/0"

    # --- data retention (days) ------------------------------------------------
    retention_chat_days: int = 365
    retention_notification_days: int = 180
    retention_ingestion_log_days: int = 365

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def show_demo(self) -> bool:
        return self.data_mode == "demo"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.environment == "production" and s.secret_key == INSECURE_DEV_SECRET:
        raise RuntimeError("SC_SECRET_KEY must be set to a strong random value in production")
    return s
