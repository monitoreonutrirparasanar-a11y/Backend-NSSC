import json
import os
from functools import lru_cache

from pydantic import field_validator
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
    firebase_service_account_json: str = ""
    firebase_service_account_b64: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str) and value.strip().startswith("["):
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value
        return value

    def effective_cors_origins(self) -> list[str]:
        origins = list(self.cors_origins)
        render_url = os.getenv("RENDER_EXTERNAL_URL")
        if render_url:
            base = render_url.rstrip("/")
            if base not in origins:
                origins.append(base)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
