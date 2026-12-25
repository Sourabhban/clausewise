"""App settings, loaded from environment variables or the .env file"""
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    gemini_api_key: str = ""
    chat_model: str = "gemini-3.6-flash"
    embeddings: Literal["local", "gemini"] = "local"
    embedding_model: str = "gemini-embedding-001"

    data_dir: Path = REPO_ROOT / "backend" / "data"
    sample_policy: Path = REPO_ROOT / "sample" / "sample-health-policy.pdf"
    frontend_dir: Path = REPO_ROOT / "frontend" / "dist"

    max_upload_mb: int = 10
    max_pages: int = 150
    keep_uploads_hours: int = 24
