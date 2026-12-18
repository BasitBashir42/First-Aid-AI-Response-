"""Configurable emergency contact loader with strict verification gating."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from src.config import EMERGENCY_CONTACTS_FILE

REQUIRED_CONTACT_FIELDS: set[str] = {
    "service_name",
    "contact_number",
    "country",
    "geographical_coverage",
    "verification_status",
    "source_reference",
    "last_verification_date",
    "enabled",
}


def load_emergency_contacts_config(
    file_path: Optional[Path] = None,
) -> dict[str, Any]:
    """Load raw emergency contacts configuration safely."""
    target = file_path or EMERGENCY_CONTACTS_FILE

    if not target.exists():
        return {
            "contacts": [],
            "error": f"Emergency contacts configuration file not found: {target.name}",
        }

    try:
        with target.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError:
        return {
            "contacts": [],
            "error": "Emergency contacts configuration contains invalid JSON.",
        }
    except OSError as exc:
        return {
            "contacts": [],
            "error": f"Unable to read emergency contacts configuration: {exc}",
        }

    if not isinstance(data, dict) or not isinstance(data.get("contacts"), list):
        return {
            "contacts": [],
            "error": "Emergency contacts configuration must contain a 'contacts' list.",
        }

    return {"contacts": data["contacts"], "error": None}


def _is_valid_contact_entry(entry: Any) -> bool:
    """Validate required fields on a single contact record."""
    if not isinstance(entry, dict):
        return False
    if not REQUIRED_CONTACT_FIELDS.issubset(entry.keys()):
        return False
    if not isinstance(entry.get("service_name"), str) or not entry["service_name"].strip():
        return False
    if not isinstance(entry.get("contact_number"), str) or not entry["contact_number"].strip():
        return False
    if not isinstance(entry.get("enabled"), bool):
        return False
    return True


def is_contact_verified_and_enabled(entry: dict[str, Any]) -> bool:
    """Return True only if a contact is structurally valid, verified, and enabled."""
    if not _is_valid_contact_entry(entry):
        return False

    status = str(entry.get("verification_status", "")).strip().lower()
    source_ref = entry.get("source_reference")
    last_date = entry.get("last_verification_date")

    return (
        status == "verified"
        and entry.get("enabled") is True
        and isinstance(source_ref, str)
        and bool(source_ref.strip())
        and isinstance(last_date, str)
        and bool(last_date.strip())
    )


def get_verified_enabled_contacts(
    file_path: Optional[Path] = None,
) -> dict[str, Any]:
    """Return verified and enabled contacts alongside summary counts and errors."""
    loaded = load_emergency_contacts_config(file_path=file_path)
    raw_contacts = loaded["contacts"]

    verified_enabled: list[dict[str, Any]] = []
    pending_or_disabled_count = 0

    for item in raw_contacts:
        if is_contact_verified_and_enabled(item):
            verified_enabled.append(item)
        else:
            pending_or_disabled_count += 1

    return {
        "verified_contacts": verified_enabled,
        "has_verified_contacts": len(verified_enabled) > 0,
        "pending_or_disabled_count": pending_or_disabled_count,
        "error": loaded["error"],
    }
