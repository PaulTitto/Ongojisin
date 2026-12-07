"""Runtime settings.

Defaults come from environment variables; anything saved through the web
Settings page is persisted to data/settings.json and overrides the defaults.
Secrets are never returned to the browser (they are masked).
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
SETTINGS_FILE = DATA_DIR / "settings.json"
MASK = "********"


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default)


class AppSettings(BaseModel):
    # --- Analyzer -------------------------------------------------------
    # mock | foundry | azure_language
    analyzer_provider: str = Field(default_factory=lambda: _env("ANALYZER_PROVIDER", "mock"))

    # Azure AI Foundry (Azure OpenAI v1 API). Leave key empty to use
    # Microsoft Entra ID / managed identity (recommended on Azure).
    foundry_endpoint: str = Field(default_factory=lambda: _env("FOUNDRY_ENDPOINT"))
    foundry_api_key: str = Field(default_factory=lambda: _env("FOUNDRY_API_KEY"))
    foundry_deployment: str = Field(default_factory=lambda: _env("FOUNDRY_DEPLOYMENT", "gpt-4o-mini"))

    # Azure AI Language (comparison / fallback)
    language_endpoint: str = Field(default_factory=lambda: _env("LANGUAGE_ENDPOINT"))
    language_key: str = Field(default_factory=lambda: _env("LANGUAGE_KEY"))

    # --- Collection -----------------------------------------------------
    keywords: list[str] = Field(default_factory=lambda: [k.strip() for k in _env("KEYWORDS", "ongojisin").split(",") if k.strip()])
    enabled_sources: list[str] = Field(default_factory=lambda: [s.strip() for s in _env("ENABLED_SOURCES", "dummy").split(",") if s.strip()])
    auto_collect: bool = False
    collect_interval_seconds: int = 60
    posts_per_source: int = 20

    # --- Source credentials --------------------------------------------
    reddit_client_id: str = Field(default_factory=lambda: _env("REDDIT_CLIENT_ID"))
    reddit_client_secret: str = Field(default_factory=lambda: _env("REDDIT_CLIENT_SECRET"))
    youtube_api_key: str = Field(default_factory=lambda: _env("YOUTUBE_API_KEY"))
    bluesky_handle: str = Field(default_factory=lambda: _env("BLUESKY_HANDLE"))
    bluesky_app_password: str = Field(default_factory=lambda: _env("BLUESKY_APP_PASSWORD"))
    x_bearer_token: str = Field(default_factory=lambda: _env("X_BEARER_TOKEN"))

    # --- Crisis detection ----------------------------------------------
    crisis_window_minutes: int = 15
    crisis_min_posts: int = 5
    crisis_negative_threshold: float = 0.6
    crisis_spike_factor: float = 2.0


SECRET_FIELDS = {
    "foundry_api_key",
    "language_key",
    "reddit_client_secret",
    "youtube_api_key",
    "bluesky_app_password",
    "x_bearer_token",
}

_lock = threading.Lock()
_current: AppSettings | None = None


def get_settings() -> AppSettings:
    global _current
    with _lock:
        if _current is None:
            base = AppSettings()
            if SETTINGS_FILE.exists():
                try:
                    saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                    base = base.model_copy(update=saved)
                except (OSError, ValueError):
                    pass
            _current = base
        return _current


def update_settings(patch: dict) -> AppSettings:
    """Apply a partial update. Masked secret values mean 'keep existing'."""
    global _current
    current = get_settings()
    clean = {}
    for key, value in patch.items():
        if key not in AppSettings.model_fields:
            continue
        if key in SECRET_FIELDS and value == MASK:
            continue
        clean[key] = value
    merged = AppSettings(**{**current.model_dump(), **clean})
    with _lock:
        _current = merged
        SETTINGS_FILE.write_text(json.dumps(merged.model_dump(), indent=2), encoding="utf-8")
    return merged


def public_view(s: AppSettings) -> dict:
    data = s.model_dump()
    for key in SECRET_FIELDS:
        data[key] = MASK if data.get(key) else ""
    return data
