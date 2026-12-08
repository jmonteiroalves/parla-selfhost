"""Configuração do bot pessoal via ambiente ou secrets montados."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _read_secret_file(name: str) -> str | None:
    """Lê um secret montado pelo Cloud Run em /secrets/<name>."""
    path = Path("/secrets") / name
    if path.exists():
        return path.read_text().strip()
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Telegram (um único dono)
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""
    telegram_user_id: int = 0

    # Google Cloud
    google_cloud_project: str = ""
    region: str = "southamerica-east1"

    # IA — o endpoint global é obrigatório para o Gemini 3.x neste projeto
    ai_model: str = "gemini-3.1-flash-lite"
    ai_fallback_model: str = "gemini-3.5-flash-lite"
    ai_region: str = "global"
    ai_temperature: float = 0.1
    ai_max_output_tokens: int = 512
    ai_timeout_seconds: int = 15

    # Firestore
    firestore_collection: str = "lancamentos"
    firestore_project: str = ""

    # Relatório mensal opcional
    report_timezone: str = "America/Sao_Paulo"

    # Painel web pessoal (single-user)
    panel_password: str = ""
    panel_session_secret: str = ""
    panel_session_days: int = 30

    # App
    log_level: str = "INFO"
    max_message_length: int = 4096
    rate_limit_per_minute: int = 60
    webhook_path: str = "/webhook"

    @property
    def project(self) -> str:
        return self.firestore_project or self.google_cloud_project

    def validate_secrets(self) -> list[str]:
        missing = []
        if not self.telegram_bot_token:
            missing.append("telegram-bot-token")
        if not self.telegram_webhook_secret:
            missing.append("telegram-webhook-secret")
        if not self.telegram_user_id:
            missing.append("telegram-user-id")
        return missing

    def load_secret_files(self) -> None:
        if not self.telegram_bot_token:
            self.telegram_bot_token = _read_secret_file("telegram-bot-token") or ""
        if not self.telegram_webhook_secret:
            self.telegram_webhook_secret = _read_secret_file("telegram-webhook-secret") or ""
        if not self.telegram_user_id:
            uid = _read_secret_file("telegram-user-id") or "0"
            self.telegram_user_id = int(uid)
        if not self.panel_password:
            self.panel_password = _read_secret_file("panel-password") or ""
        if not self.panel_session_secret:
            self.panel_session_secret = _read_secret_file("panel-session-secret") or ""


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.load_secret_files()
    return settings
