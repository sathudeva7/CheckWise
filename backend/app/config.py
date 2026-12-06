from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """All configuration comes from environment variables or the repo-root .env file."""

    model_config = SettingsConfigDict(
        env_file=_REPO_ROOT / ".env", extra="ignore", env_ignore_empty=True
    )

    env: str = "development"  # development | test | production

    # Gemini (the required Google AI core). Model names live here, never in code.
    gemini_api_key: str = ""
    gemini_flash_model: str = ""
    gemini_pro_model: str = ""
    gemini_timeout_s: float = 8.0
    gemini_thinking_budget: int | None = None  # reasoning tokens; tune for latency (research R1)

    # Telegram (demo channel)
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""

    # Privacy: secret for pseudonymous user ids (HMAC). Never store raw chat ids.
    user_id_secret: str = ""

    # Data
    database_url: str = "postgresql+asyncpg://suraksha:suraksha@localhost:5432/suraksha"
    redis_url: str = "redis://localhost:6380/0"
    # Where the app API keeps its rate-limit counters. "memory" needs no Redis server, for a demo
    # on ONE server process: counts are lost on restart and not shared (see api/rate_limit.py).
    rate_limit_store: Literal["redis", "memory"] = "redis"
    media_dir: Path = _REPO_ROOT / ".media"
    media_retention_days: int = 30

    # Complaint desk (spec 007)
    # Fernet key for complainants' name, NIC and phone. Empty: identity routes answer 503 and
    # nothing is stored in plain text (research R8).
    identity_key: str = ""
    # Authority Desk sign-in: "firebase" (ID tokens) or "dev" (`Bearer dev:<uid>`, local only).
    desk_auth: Literal["firebase", "dev"] = "firebase"
    firebase_project_id: str = ""
    # Competition demo only: anyone who creates a Firebase account on the desk becomes an active
    # admin, with full access including complainants' identity (still logged). Off by default.
    desk_open_signup: bool = False

    # Family alert: the email sent to the person an app user chose (app/family/).
    # Needs SMTP_HOST, MAIL_FROM and IDENTITY_KEY (the contact is stored encrypted). Without
    # them the app says the family alert is not available and nothing is stored or sent.
    smtp_host: str = ""
    smtp_port: int = 587  # STARTTLS; 465 uses TLS from the start
    smtp_username: str = ""
    smtp_password: str = ""
    mail_from: str = ""  # the address the alerts come from

    @property
    def family_alert_available(self) -> bool:
        return bool(self.smtp_host and self.mail_from and self.identity_key)

    def check_safe_to_start(self) -> None:
        """Refuse settings that must never run in production."""
        if self.is_production and self.desk_auth == "dev":
            raise RuntimeError("DESK_AUTH=dev is not allowed when ENV=production")

    @property
    def is_production(self) -> bool:
        return self.env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
