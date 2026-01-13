"""
Configuration settings for Multi-Agent Workflow Automator.
Handles environment variables and application settings with GDPR compliance.
"""

from functools import lru_cache
from typing import Optional, List
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    # Application
    app_name: str = "Multi-Agent Workflow Automator"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: str = "development"

    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_prefix: str = "/api/v1"
    cors_origins: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    # LLM Configuration
    llm_provider: str = "groq"  # groq, gemini, deepseek, glm, openai

    # Groq
    groq_api_key: Optional[str] = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "moonshotai/kimi-k2-instruct-0905"

    # Gemini (via OpenAI-compatible API)
    gemini_api_key: Optional[str] = None
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    gemini_model: str = "gemini-2.5-flash-lite"

    deepseek_api_key: Optional[str] = None
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"

    glm_api_key: Optional[str] = None
    glm_base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    glm_model: str = "glm-4"

    openai_api_key: Optional[str] = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4-turbo-preview"

    # On-premise LLM (GDPR compliant) / Ollama
    local_llm_enabled: bool = False
    local_llm_url: str = "http://localhost:11434"
    local_llm_model: str = "deepseek-v3:latest"
    ollama_api_key: Optional[str] = None

    # Search Configuration
    google_search_api_key: Optional[str] = None
    google_search_cx: Optional[str] = None
    use_duckduckgo_fallback: bool = True
    max_search_results: int = 10

    # German NLP
    spacy_model: str = "de_core_news_lg"
    languagetool_url: str = "http://localhost:8081"
    languagetool_enabled: bool = True

    # Database (GDPR: on-premise PostgreSQL)
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/workflow_automator"
    database_echo: bool = False

    # Redis (GDPR: on-premise Redis)
    redis_url: str = "redis://localhost:6379/0"
    redis_ttl: int = 3600

    # Celery
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # PDF Generation
    pdf_output_dir: str = "./output/reports"
    pdf_template_dir: str = "./templates/pdf"
    company_logo_path: Optional[str] = None

    # Workflow Settings
    max_iterations: int = 4
    min_iterations: int = 2
    parallel_agents: bool = True
    agent_timeout: int = 300  # seconds

    # Quality Thresholds
    completeness_threshold: float = 0.55
    accuracy_threshold: float = 0.53
    min_sources_required: int = 5

    # GDPR Compliance
    gdpr_mode: bool = True
    data_retention_days: int = 30
    audit_logging: bool = True
    anonymize_logs: bool = True

    # Security
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    class Config:
        env_file = ("../.env", ".env")  # Check parent dir first, then current
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Convenience access
settings = get_settings()
