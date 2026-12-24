from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./visitors.db"
    sql_server: str = ""
    sql_database: str = "visitors"
    sendgrid_api_key: str = ""
    email_from: str = ""
    acs_endpoint: str = ""
    public_origin: str = ""
    cookie_secure: bool = True
    testing: bool = False
    frontend_dir: str = "../frontend/dist/browser"


@lru_cache
def settings() -> Settings:
    return Settings()
