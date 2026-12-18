"""Automated tests for src/escalation.py and src/emergency_contacts.py."""

from __future__ import annotations

import json
from pathlib import Path

from src.emergency_contacts import get_verified_enabled_contacts
from src.escalation import build_escalation_package
from src.rules_engine import evaluate_screening

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "test_protocol.json"


def _load_fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_default_emergency_contacts_do_not_expose_pending_entries() -> None:
    """Default Pakistani candidate contacts must remain hidden while pending_verification."""
    contacts_info = get_verified_enabled_contacts()

    assert contacts_info["error"] is None
    assert contacts_info["has_verified_contacts"] is False
    assert contacts_info["verified_contacts"] == []
    assert contacts_info["pending_or_disabled_count"] >= 3


def test_only_verified_and_enabled_contacts_are_returned(tmp_path: Path) -> None:
    contacts_file = tmp_path / "contacts.json"
    contacts_file.write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "contacts": [
                    {
                        "service_name": "Verified Synthetic Service",
                        "contact_number": "9999",
                        "country": "Testland",
                        "geographical_coverage": "Test District",
                        "verification_status": "verified",
                        "source_reference": "Official Directory",
                        "last_verification_date": "2026-01-15",
                        "enabled": True,
                    },
                    {
                        "service_name": "Verified But Disabled Service",
                        "contact_number": "8888",
                        "country": "Testland",
                        "geographical_coverage": "Test District",
                        "verification_status": "verified",
                        "source_reference": "Official Directory",
                        "last_verification_date": "2026-01-15",
                        "enabled": False,
                    },
                    {
                        "service_name": "Enabled But Pending Service",
                        "contact_number": "7777",
                        "country": "Testland",
                        "geographical_coverage": "Unknown",
                        "verification_status": "pending_verification",
                        "source_reference": None,
                        "last_verification_date": None,
                        "enabled": True,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    info = get_verified_enabled_contacts(file_path=contacts_file)
    assert info["has_verified_contacts"] is True
    assert len(info["verified_contacts"]) == 1
    assert info["verified_contacts"][0]["service_name"] == "Verified Synthetic Service"
    assert info["pending_or_disabled_count"] == 2


def test_missing_contacts_file_handled_gracefully(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.json"
    info = get_verified_enabled_contacts(file_path=missing)

    assert info["has_verified_contacts"] is False
    assert info["verified_contacts"] == []
    assert info["error"] is not None


def test_build_escalation_package_routes_triggered_message(tmp_path: Path) -> None:
    protocol = _load_fixture()
    evaluation = evaluate_screening(protocol, {"q_alpha": "yes", "q_beta": "no"})
    missing_contacts = tmp_path / "missing_contacts.json"

    package = build_escalation_package(
        protocol, evaluation, contacts_file=missing_contacts
    )

    assert package["escalation_required"] is True
    assert package["priority"] == "high"
    assert len(package["messages"]) == 1
    assert package["messages"][0]["escalation_id"] == "esc_urgent_alpha"
    assert package["contacts_available"] is False
    assert package["fallback_contact_notice"]
