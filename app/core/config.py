from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "NSSC API"
    api_prefix: str = "/api/v1"
    secret_key: str = "change-this-secret-in-production"
    access_token_expire_minutes: int = 120
    refresh_token_expire_minutes: int = 60 * 24 * 7
    cors_origins: list[str] = [
        "http://localhost:4200",
        "https://nssc-ac270.web.app",
        "https://nssc-ac270.firebaseapp.com",
    ]
    firebase_project_id: str = "nssc-ac270"
    firebase_credentials_path: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
