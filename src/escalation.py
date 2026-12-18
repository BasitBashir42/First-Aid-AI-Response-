"""Emergency escalation message and verified contact coordinator."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from src.emergency_contacts import get_verified_enabled_contacts
from src.protocol_loader import is_protocol_clinically_approved

DEFAULT_UNVERIFIED_CONTACT_NOTICE = (
    "No verified local emergency contact numbers are currently enabled in configuration. "
    "Seek immediate help from your local emergency services or nearest hospital."
)


def get_escalation_messages(
    protocol: dict[str, Any],
    triggered_escalation_ids: Optional[list[str]] = None,
) -> list[dict[str, Any]]:
    """Retrieve approved escalation messages from protocol data."""
    if not is_protocol_clinically_approved(protocol):
        return []

    raw_escalations = protocol.get("escalation", [])
    if not isinstance(raw_escalations, list):
        return []

    valid_items: list[dict[str, Any]] = []
    for item in raw_escalations:
        if not isinstance(item, dict):
            continue
        message = item.get("message")
        if not isinstance(message, str) or not message.strip():
            continue
        valid_items.append(
            {
                "escalation_id": str(item.get("escalation_id", "")).strip(),
                "title": str(item.get("title", "Emergency Escalation")).strip(),
                "message": message.strip(),
                "priority": str(item.get("priority", "high")).strip().lower(),
            }
        )

    if triggered_escalation_ids:
        id_set = set(triggered_escalation_ids)
        matched = [
            item for item in valid_items if item["escalation_id"] in id_set
        ]
        if matched:
            return matched

    return valid_items


def build_escalation_package(
    protocol: dict[str, Any],
    evaluation_result: dict[str, Any],
    contacts_file: Optional[Path] = None,
) -> dict[str, Any]:
    """Combine rules-engine escalation state with approved messages and verified contacts."""
    escalation_required = bool(evaluation_result.get("escalation_required", False))
    triggered_ids = evaluation_result.get("triggered_escalation_ids", [])
    matched_red_flags = evaluation_result.get("matched_rules", [])

    contacts_info = get_verified_enabled_contacts(file_path=contacts_file)
    messages = (
        get_escalation_messages(protocol, triggered_escalation_ids=triggered_ids)
        if escalation_required
        else []
    )

    return {
        "escalation_required": escalation_required,
        "priority": "high" if escalation_required else "standard",
        "messages": messages,
        "matched_red_flags": matched_red_flags,
        "verified_contacts": contacts_info["verified_contacts"],
        "contacts_available": contacts_info["has_verified_contacts"],
        "contacts_error": contacts_info["error"],
        "fallback_contact_notice": DEFAULT_UNVERIFIED_CONTACT_NOTICE,
    }
