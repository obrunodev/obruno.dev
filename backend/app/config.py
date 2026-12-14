from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    port: int = 8080
    log_level: str = "INFO"
    allowed_origins: str = "http://localhost:3000"

    # GCP & Vertex AI (Google ADK)
    google_genai_use_vertexai: bool = True
    google_cloud_project: str = "obruno-dev-prod"
    google_cloud_location: str = "global"

    # Per-agent model configuration (supports post-V1 Flash vs Pro benchmarks)
    model_concierge: str = "gemini-3.5-flash"
    model_job_fit: str = "gemini-3.5-flash"
    model_project_architect: str = "gemini-3.5-flash"
    max_output_tokens: int = Field(default=1536, ge=256, le=4096)
    thinking_budget: int = Field(default=0, ge=0, le=4096)

    # Storage
    storage_backend: Literal["firestore", "memory"] = "memory"
    firestore_database: str = "(default)"
    session_ttl_days: int = Field(default=30, ge=1, le=90)
    share_ttl_days: int = Field(default=30, ge=1, le=90)

    # Rate limits (sliding window)
    rate_limit_chat_per_hour: int = Field(default=20, ge=1)
    rate_limit_deep_per_hour: int = Field(default=6, ge=1)
    rate_limit_global_daily: int = Field(default=400, ge=1)

    # Observability
    enable_cloud_trace: bool = False
    otel_service_name: str = "obruno-agent"

    # Optional email alert on lead creation (Resend)
    resend_api_key: str = ""
    lead_notify_to: str = "brunorpdev@gmail.com"
    lead_notify_from: str = "onboarding@resend.dev"

    # Paths
    knowledge_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parent.parent / "knowledge"
    )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
