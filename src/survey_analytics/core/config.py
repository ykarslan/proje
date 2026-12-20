from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    supabase_url: str = ""
    supabase_key: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "survey-files"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    max_upload_size_mb: int = 20
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def resolved_supabase_key(self) -> str:
        return (self.supabase_service_role_key or self.supabase_key).strip()

    @property
    def is_supabase_configured(self) -> bool:
        return bool(self.supabase_url.strip() and self.resolved_supabase_key)

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())


settings = Settings()
