from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All environment variables from ARCHITEKTUR.md section 13."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    fake_mode: bool = True
    dry_run: bool = True
    database_url: str = "postgresql+psycopg://postloop:postloop@localhost:5432/postloop"
    public_base_url: str = "http://localhost:8000"
    secret_key: str = "change-me-dev-only"
    master_key: str = ""
    s3_endpoint_url: str = ""
    s3_bucket: str = "postloop"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_region: str = "us-east-1"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: str = "postloop@example.com"
    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_config_id: str = ""
    google_client_id: str = ""
    google_api_key: str = ""
    operator_emails: str = ""
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
