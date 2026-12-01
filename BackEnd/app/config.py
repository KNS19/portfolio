import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DEFAULT_MODELS = "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-2.5-flash-lite"


def _csv(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


@dataclass
class Settings:
    gemini_api_keys: list[str] = field(default_factory=lambda: _csv(os.getenv("GEMINI_API_KEYS", "")))
    gemini_models: list[str] = field(default_factory=lambda: _csv(os.getenv("GEMINI_MODELS") or DEFAULT_MODELS))
    gemini_embed_model: str = os.getenv("GEMINI_EMBED_MODEL") or "gemini-embedding-001"
    classifier_url: str = os.getenv("CLASSIFIER_URL", "")
    github_token: str | None = os.getenv("GITHUB_TOKEN") or None
    allowed_origins: list[str] = field(
        default_factory=lambda: [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
    )
    trust_proxy: bool = os.getenv("TRUST_PROXY", "0") == "1"
    rate_limit_per_hour: int = int(os.getenv("RATE_LIMIT_PER_HOUR", "20"))
    daily_chat_limit: int = int(os.getenv("DAILY_CHAT_LIMIT", "300"))
    document_uploads_enabled: bool = os.getenv("ENABLE_DOCUMENT_UPLOADS") == "1"
    ocr_url: str = os.getenv("OCR_URL", "")
    ocr_token: str = os.getenv("OCR_TOKEN", "")
    database_url: str = os.getenv("DATABASE_URL", "")
    github_client_id: str = os.getenv("GITHUB_CLIENT_ID", "")
    github_client_secret: str = os.getenv("GITHUB_CLIENT_SECRET", "")
    session_secret: str = os.getenv("SESSION_SECRET", "")
    admin_users: list[str] = field(default_factory=lambda: [u.lower() for u in _csv(os.getenv("ADMIN_USERS") or "KNS19,KNS47")])
    profile_path: Path = BASE_DIR / "data" / "profile.json"
    frontend_dist: Path = BASE_DIR.parent / "FrontEnd" / "dist"


settings = Settings()
