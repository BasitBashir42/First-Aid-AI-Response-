"""Automated tests for src/rules_engine.py using synthetic test fixtures."""

from __future__ import annotations

import json
from pathlib import Path

from src.rules_engine import evaluate_screening

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "test_protocol.json"


def _load_fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_single_red_flag_detected_and_triggers_escalation() -> None:
    protocol = _load_fixture()
    result = evaluate_screening(protocol, {"q_alpha": "yes", "q_beta": "no", "q_gamma": "low"})

    assert result["red_flag_detected"] is True
    assert result["escalation_required"] is True
    assert result["decision_status"] == "configured_red_flag_detected"
    assert result["is_clinical_clearance"] is False
    assert [r["rule_id"] for r in result["matched_rules"]] == ["rf_alpha_yes"]
    assert result["triggered_escalation_ids"] == ["esc_urgent_alpha"]


def test_compound_all_of_rule_requires_all_conditions() -> None:
    protocol = _load_fixture()

    # Only q_beta is yes; q_gamma is low -> compound rule should NOT trigger
    partial = evaluate_screening(protocol, {"q_alpha": "no", "q_beta": "yes", "q_gamma": "low"})
    assert partial["red_flag_detected"] is False
    assert partial["escalation_required"] is False

    # Both q_beta is yes AND q_gamma is high -> compound rule triggers
    matched = evaluate_screening(protocol, {"q_alpha": "no", "q_beta": "yes", "q_gamma": "high"})
    assert matched["red_flag_detected"] is True
    assert matched["escalation_required"] is True
    assert [r["rule_id"] for r in matched["matched_rules"]] == ["rf_beta_and_high_gamma"]
    assert matched["triggered_escalation_ids"] == ["esc_urgent_combined"]


def test_no_red_flags_is_never_marked_as_clinical_clearance() -> None:
    protocol = _load_fixture()
    result = evaluate_screening(protocol, {"q_alpha": "no", "q_beta": "no", "q_gamma": "low"})

    assert result["red_flag_detected"] is False
    assert result["escalation_required"] is False
    assert result["matched_rules"] == []
    assert result["decision_status"] == "no_configured_red_flags_detected"
    assert result["is_clinical_clearance"] is False


def test_unanswered_screening_values_do_not_crash_engine() -> None:
    protocol = _load_fixture()
    result = evaluate_screening(protocol, {"q_alpha": None, "q_beta": None})

    assert result["red_flag_detected"] is False
    assert result["escalation_required"] is False
    assert result["decision_status"] == "no_configured_red_flags_detected"


def test_rules_engine_rejects_unreviewed_protocol() -> None:
    protocol = _load_fixture()
    protocol["content_status"] = "draft_not_clinically_reviewed"

    result = evaluate_screening(protocol, {"q_alpha": "yes"})
    assert result["decision_status"] == "protocol_not_approved"
    assert result["red_flag_detected"] is False
    assert result["escalation_required"] is False
