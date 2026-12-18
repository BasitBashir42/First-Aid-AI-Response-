"""Application configuration and secret resolution utilities."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

# Load local .env file if present (no-op on Streamlit Community Cloud).
load_dotenv()

BASE_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = BASE_DIR / "data"
PROTOCOLS_DIR: Path = DATA_DIR / "protocols"
EMERGENCY_CONTACTS_FILE: Path = DATA_DIR / "emergency_contacts.json"
APP_CONFIG_FILE: Path = DATA_DIR / "app_config.json"

DEFAULT_APP_CONFIG: dict[str, Any] = {
    "app_name": "First-Aid AI Response",
    "app_subtitle": "An AI-Assisted First-Aid Guidance and Emergency Support System",
    "app_version": "0.1.0-mvp",
    "default_language": "en",
    "supported_protocol_versions": ["1.0.0"],
    "approved_content_status": "approved_clinically_reviewed",
    "ai": {
        "provider": "groq",
        "default_model": "llama-3.1-8b-instant",
        "timeout_seconds": 15,
        "temperature": 0.2,
        "max_tokens": 400,
        "min_response_chars": 15,
        "max_response_chars": 1200,
    },
}


def load_app_config(config_path: Optional[Path] = None) -> dict[str, Any]:
    """Load application configuration from JSON with safe defaults on failure."""
    target_path = config_path or APP_CONFIG_FILE
    merged = json.loads(json.dumps(DEFAULT_APP_CONFIG))  # Deep copy of defaults

    if not target_path.exists():
        return merged

    try:
        with target_path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
        if not isinstance(raw, dict):
            return merged

        for key, value in raw.items():
            if key == "ai" and isinstance(value, dict):
                merged["ai"].update(value)
            else:
                merged[key] = value
    except (OSError, json.JSONDecodeError):
        return merged

    return merged


def _read_streamlit_secret(key: str) -> Optional[str]:
    """Safely read a key from Streamlit secrets without failing outside Streamlit."""
    try:
        import streamlit as st

        if key in st.secrets:
            value = st.secrets[key]
            if isinstance(value, str) and value.strip():
                return value.strip()
    except Exception:
        return None
    return None


def get_groq_api_key() -> Optional[str]:
    """Retrieve the Groq API key from Streamlit secrets or environment variables."""
    secret_val = _read_streamlit_secret("GROQ_API_KEY")
    if secret_val:
        return secret_val

    env_val = os.getenv("GROQ_API_KEY", "").strip()
    return env_val or None


def get_groq_model(app_config: Optional[dict[str, Any]] = None) -> str:
    """Resolve the configured Groq model name."""
    secret_val = _read_streamlit_secret("GROQ_MODEL")
    if secret_val:
        return secret_val

    env_val = os.getenv("GROQ_MODEL", "").strip()
    if env_val:
        return env_val

    cfg = app_config or load_app_config()
    ai_cfg = cfg.get("ai", {})
    default_model = ai_cfg.get("default_model")
    if isinstance(default_model, str) and default_model.strip():
        return default_model.strip()

    return DEFAULT_APP_CONFIG["ai"]["default_model"]


def get_supported_protocol_versions(app_config: Optional[dict[str, Any]] = None) -> set[str]:
    """Return the set of supported protocol schema versions."""
    cfg = app_config or load_app_config()
    versions = cfg.get("supported_protocol_versions", ["1.0.0"])
    if isinstance(versions, list) and versions:
        return {str(v) for v in versions}
    return {"1.0.0"}


def get_approved_content_status(app_config: Optional[dict[str, Any]] = None) -> str:
    """Return the required content_status string for clinically approved protocols."""
    cfg = app_config or load_app_config()
    status = cfg.get("approved_content_status")
    if isinstance(status, str) and status.strip():
        return status.strip()
    return DEFAULT_APP_CONFIG["approved_content_status"]
