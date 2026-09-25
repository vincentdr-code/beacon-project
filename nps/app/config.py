from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env.local", extra="ignore")

    database_url: str = "sqlite:///./nps.db"
    admin_password: str = ""
    session_secret: str = ""
    ip_hash_salt: str = "dev-salt-change-me"
    cookie_secure: bool = False
    rate_limit_per_hour: int = 20
    # Per-IP limit while a survey is in audience mode (a whole room shares one campus IP).
    audience_rate_limit_per_hour: int = 300
    app_env: str = "development"
    demo_beacon_url: str = ""  # site shown in /admin/demo, e.g. https://beacon.example
    anthropic_api_key: str = ""  # enables the AI comment summary in /admin/demo


@lru_cache
def get_settings() -> Settings:
    return Settings()
