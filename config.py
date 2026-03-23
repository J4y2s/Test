from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    app_name: str = "SunoClone AI Music Generator"
    app_version: str = "1.0.0"
    debug: bool = False

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Model settings
    model_name: str = "facebook/musicgen-medium"  # small | medium | large | melody
    device: str = "cuda"  # cuda | cpu
    max_duration: int = 30  # seconds
    default_duration: int = 10  # seconds

    # Storage
    output_dir: str = "outputs"
    upload_dir: str = "uploads"

    # Database
    database_url: str = "sqlite+aiosqlite:///./music_gen.db"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # Auth (JWT)
    secret_key: str = "change-me-in-production-use-a-long-random-string"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24  # 24h

    # Rate limiting
    max_generations_per_hour: int = 10

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
