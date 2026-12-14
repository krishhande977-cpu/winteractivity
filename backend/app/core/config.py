from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "DeployBot"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "deploybot-super-secret-jwt-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    CORS_ORIGIN_REGEX: str = r"https://.*\.netlify\.app"

    # Database
    DATABASE_URL: str = "postgresql+psycopg://deploybot:deploybot@localhost:5432/deploybot"
    AUTO_SQLITE_FALLBACK: bool = True
    SQLITE_FALLBACK_PATH: str = "./deploybot_local.db"

    # Demo mode
    DEMO_MODE: bool = True

    # GitHub
    GITHUB_WEBHOOK_SECRET: str = "deploybot-github-webhook-secret"
    GITHUB_TOKEN: str = ""

    # AI / LLM
    LLM_PROVIDER: str = "auto"  # auto | openai | gemini | mock
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # Automation & Notifications
    N8N_WEBHOOK_URL: str = ""
    SLACK_WEBHOOK_URL: str = ""
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
