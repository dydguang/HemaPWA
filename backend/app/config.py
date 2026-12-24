from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./data/app.db"
    storage_dir: str = "storage"
    cors_origins: str = "http://localhost:5173"
    llm_endpoint: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "structured-medical-notes"
    ocr_provider: str = "paddle"
    ocr_api_endpoint: str | None = None
    ocr_api_key: str | None = None
    ocr_model: str = "gpt-4o-mini"
    ocr_task: str = "advanced_recognition"
    app_password: str | None = None
    auth_secret: str = "change-this-secret"
    auth_token_hours: int = 12
    delete_lab_original_after_confirm: bool = True
    max_upload_mb: int = 15
    allowed_upload_content_types: str = "image/jpeg,image/png,image/webp"
    allow_external_ocr: bool = False
    external_data_transfer_acknowledged: bool = False
    ocr_queue_enabled: bool = True
    ocr_worker_poll_seconds: float = 2.0
    ocr_job_max_attempts: int = 3
    ocr_job_stale_minutes: int = 15

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_upload_content_type_list(self) -> list[str]:
        return [item.strip().lower() for item in self.allowed_upload_content_types.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
