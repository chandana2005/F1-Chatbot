
"""
Configuration management for F1 Chatbot backend.
Loads environment variables from .env securely using Pydantic Settings.
Never exposes API keys in frontend responses or logs.
"""

from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


# Project root path (directory containing .env)
BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_FILE_PATH = BASE_DIR / ".env"


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables and .env file.
    """

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server settings
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "info"

    # Gemini AI configuration
    gemini_api_key: Optional[str] = None
    gemini_model: str = "gemini-3.5-flash-lite"

    # Tavily web search configuration
    tavily_api_key: Optional[str] = None

    # F1 External API base URLs
    jolpica_base_url: str = "https://api.jolpi.ca/ergast/f1"
    openf1_base_url: str = "https://api.openf1.org/v1"

    # Request timeouts in seconds
    api_timeout_seconds: float = 12.0

    @property
    def is_gemini_configured(self) -> bool:
        return bool(
            self.gemini_api_key
            and self.gemini_api_key.strip()
            and self.gemini_api_key != "your_gemini_api_key_here"
        )

    @property
    def is_tavily_configured(self) -> bool:
        return bool(
            self.tavily_api_key
            and self.tavily_api_key.strip()
        )


# Singleton settings instance
settings = Settings()
