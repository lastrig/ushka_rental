from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "postgresql+psycopg2://ebike:ebike@localhost:5432/ebike"
    secret_key: str
    fernet_key: str
    access_token_expire_minutes: int = 480

    admin_email: str | None = None
    admin_password: str | None = None
    admin_full_name: str = "Администратор"
    seed_demo_data: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
