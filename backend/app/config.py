from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "CEO Interview Coach API"
    database_url: str = "sqlite:///./ceo_interview.db"
    media_dir: str = "./media"
    api_base_url: str = "http://localhost:8000"
    openai_api_key: str | None = None
    gcs_bucket_name: str | None = None
    google_cloud_project: str | None = None
    use_gcs: bool = False
    enable_placeholder_tts: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
Path(settings.media_dir).mkdir(parents=True, exist_ok=True)
