from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    postgres_user: str = "swarm"
    postgres_db: str = "swarm"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_password: SecretStr = Field(min_length=12)
    jwt_secret: SecretStr = Field(min_length=32)
    demo_user: str = Field(min_length=1, max_length=64)
    demo_password: SecretStr = Field(min_length=12, max_length=128)
    token_minutes: int = Field(default=30, ge=1, le=1440)

    @property
    def url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
            query={"connect_timeout": "4"},
        )


@lru_cache
def settings() -> Settings:
    return Settings()
