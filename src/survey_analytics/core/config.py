"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Uygulama yapılandırma ayarlarını ortam değişkenlerinden ve .env dosyasından yükler.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Ortam değişkenlerinden veya .env dosyasından yüklenen uygulama ayarları."""

    # Supabase bağlantı ve depolama ayarları
    supabase_url: str = ""
    supabase_key: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "survey-files"

    # Gemini yapay zeka API ayarları
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Uygulama ve isteğe bağlı REST API sunucu ayarları
    max_upload_size_mb: int = 20
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def resolved_supabase_key(self) -> str:
        """Öncelikle service role anahtarını, yoksa genel Supabase anahtarını döndürür."""
        return (self.supabase_service_role_key or self.supabase_key).strip()

    @property
    def is_supabase_configured(self) -> bool:
        """Supabase URL ve erişim anahtarının tanımlı olup olmadığını kontrol eder."""
        return bool(self.supabase_url.strip() and self.resolved_supabase_key)

    @property
    def is_gemini_configured(self) -> bool:
        """Gemini API anahtarının tanımlı olup olmadığını kontrol eder."""
        return bool(self.gemini_api_key.strip())


# Uygulama genelinde kullanılan paylaşımlı ayar nesnesi
settings = Settings()
