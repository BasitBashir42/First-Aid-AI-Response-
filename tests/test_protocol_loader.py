"""Automated tests for src/protocol_loader.py and clinical review gating."""

from __future__ import annotations

import json
from pathlib import Path

from src.guidance import get_approved_instructions
from src.protocol_loader import ProtocolLoader, is_protocol_clinically_approved

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
SYNTHETIC_PROTOCOL_PATH = FIXTURES_DIR / "test_protocol.json"


def test_load_synthetic_approved_protocol() -> None:
    loader = ProtocolLoader(protocols_dir=FIXTURES_DIR)
    result = loader.load_protocol_from_file(SYNTHETIC_PROTOCOL_PATH)

    assert result.is_valid_schema is True
    assert result.is_clinically_approved is True
    assert result.status_code == "approved"
    assert result.protocol is not None
    assert result.protocol_id == "synthetic_test_protocol"


def test_missing_protocol_file_returns_not_found(tmp_path: Path) -> None:
    loader = ProtocolLoader(protocols_dir=tmp_path)
    result = loader.load_protocol_by_id("nonexistent_emergency")

    assert result.is_valid_schema is False
    assert result.is_clinically_approved is False
    assert result.status_code == "not_found"
    assert result.protocol is None


def test_invalid_json_syntax_handled_gracefully(tmp_path: Path) -> None:
    bad_file = tmp_path / "corrupted.json"
    bad_file.write_text("{ invalid json: [", encoding="utf-8")

    loader = ProtocolLoader(protocols_dir=tmp_path)
    result = loader.load_protocol_from_file(bad_file)

    assert result.is_valid_schema is False
    assert result.is_clinically_approved is False
    assert result.status_code == "invalid_json"
    assert result.protocol is None


def test_missing_required_fields_rejected(tmp_path: Path) -> None:
    incomplete = tmp_path / "incomplete.json"
    incomplete.write_text(json.dumps({"protocol_id": "partial"}), encoding="utf-8")

    loader = ProtocolLoader(protocols_dir=tmp_path)
    result = loader.load_protocol_from_file(incomplete)

    assert result.is_valid_schema is False
    assert result.is_clinically_approved is False
    assert result.status_code == "invalid_schema"
    assert result.error_message is not None


def test_unsupported_protocol_version_rejected(tmp_path: Path) -> None:
    data = json.loads(SYNTHETIC_PROTOCOL_PATH.read_text(encoding="utf-8"))
    data["version"] = "9.9.9"
    bad_ver_file = tmp_path / "future_version.json"
    bad_ver_file.write_text(json.dumps(data), encoding="utf-8")

    loader = ProtocolLoader(protocols_dir=tmp_path, supported_versions={"1.0.0"})
    result = loader.load_protocol_from_file(bad_ver_file)

    assert result.is_valid_schema is False
    assert result.is_clinically_approved is False
    assert result.status_code == "unsupported_version"


def test_unreviewed_protocol_cannot_activate_clinical_guidance(tmp_path: Path) -> None:
    data = json.loads(SYNTHETIC_PROTOCOL_PATH.read_text(encoding="utf-8"))
    data["content_status"] = "draft_not_clinically_reviewed"
    data["clinical_review"]["reviewed"] = False
    draft_file = tmp_path / "draft_protocol.json"
    draft_file.write_text(json.dumps(data), encoding="utf-8")

    loader = ProtocolLoader(protocols_dir=tmp_path)
    result = loader.load_protocol_from_file(draft_file)

    assert result.is_valid_schema is True
    assert result.is_clinically_approved is False
    assert result.status_code == "unreviewed"

    # Guidance module must also refuse to expose steps from unreviewed protocols
    guidance = get_approved_instructions(result.protocol)
    assert guidance["is_available"] is False
    assert guidance["steps"] == []


def test_approved_status_requires_reviewer_metadata_and_instructions() -> None:
    data = json.loads(SYNTHETIC_PROTOCOL_PATH.read_text(encoding="utf-8"))
    data["clinical_review"]["reviewer"] = None
    assert is_protocol_clinically_approved(data) is False

    data["clinical_review"]["reviewer"] = "QA Reviewer"
    data["instructions"] = []
    assert is_protocol_clinically_approved(data) is False


def test_mvp_draft_protocols_are_valid_schema_and_safely_locked() -> None:
    """Confirm the three real MVP protocol templates load cleanly and remain unreviewed."""
    loader = ProtocolLoader()
    expected_ids = ["severe_bleeding", "burns_scalds", "choking"]

    for protocol_id in expected_ids:
        result = loader.load_protocol_by_id(protocol_id)
        assert result.is_valid_schema is True
        assert result.is_clinically_approved is False
        assert result.status_code == "unreviewed"
