"""Deterministic Python rules-based safety engine."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from src.protocol_loader import is_protocol_clinically_approved


def _evaluate_leaf_condition(
    condition: dict[str, Any], answers: dict[str, Any]
) -> bool:
    """Evaluate a single deterministic condition against normalized answers."""
    question_id = condition.get("question_id")
    operator = str(condition.get("operator", "equals")).strip().lower()
    expected = condition.get("expected_value")

    if not isinstance(question_id, str) or question_id not in answers:
        return False

    actual = answers.get(question_id)
    if actual is None:
        return False

    actual_norm = str(actual).strip().lower()

    if operator == "equals":
        return actual_norm == str(expected).strip().lower()

    if operator == "not_equals":
        return actual_norm != str(expected).strip().lower()

    if operator == "in" and isinstance(expected, list):
        expected_set = {str(item).strip().lower() for item in expected}
        return actual_norm in expected_set

    return False


def _evaluate_condition(condition: Any, answers: dict[str, Any]) -> bool:
    """Evaluate simple or compound (all_of / any_of) rule conditions."""
    if not isinstance(condition, dict):
        return False

    if "all_of" in condition and isinstance(condition["all_of"], list):
        sub_conditions = condition["all_of"]
        return bool(sub_conditions) and all(
            _evaluate_condition(sub, answers) for sub in sub_conditions
        )

    if "any_of" in condition and isinstance(condition["any_of"], list):
        sub_conditions = condition["any_of"]
        return any(_evaluate_condition(sub, answers) for sub in sub_conditions)

    return _evaluate_leaf_condition(condition, answers)


def evaluate_screening(
    protocol: dict[str, Any],
    screening_answers: dict[str, Any],
) -> dict[str, Any]:
    """Deterministically evaluate screening answers against configured red flags.

    Note:
        Absence of a configured red flag is a software evaluation outcome,
        never a clinical clearance decision.
    """
    timestamp = datetime.now(timezone.utc).isoformat()

    if not is_protocol_clinically_approved(protocol):
        return {
            "red_flag_detected": False,
            "escalation_required": False,
            "matched_rules": [],
            "triggered_escalation_ids": [],
            "decision_status": "protocol_not_approved",
            "is_clinical_clearance": False,
            "evaluated_at": timestamp,
        }

    red_flags = protocol.get("red_flags", [])
    matched_rules: list[dict[str, Any]] = []
    triggered_escalation_ids: list[str] = []

    for rule in red_flags:
        if not isinstance(rule, dict):
            continue

        condition = rule.get("condition")
        if _evaluate_condition(condition, screening_answers):
            rule_summary = {
                "rule_id": str(rule.get("rule_id", "unknown_rule")),
                "label": str(rule.get("label", "Configured warning sign")),
                "description": str(rule.get("description", "")),
                "severity": str(rule.get("severity", "high")),
                "triggers_escalation": bool(rule.get("triggers_escalation", True)),
                "escalation_id": rule.get("escalation_id"),
            }
            matched_rules.append(rule_summary)

            esc_id = rule_summary.get("escalation_id")
            if (
                rule_summary["triggers_escalation"]
                and isinstance(esc_id, str)
                and esc_id.strip()
                and esc_id not in triggered_escalation_ids
            ):
                triggered_escalation_ids.append(esc_id.strip())

    red_flag_detected = len(matched_rules) > 0
    escalation_required = any(
        rule["triggers_escalation"] for rule in matched_rules
    )

    decision_status = (
        "configured_red_flag_detected"
        if red_flag_detected
        else "no_configured_red_flags_detected"
    )

    return {
        "red_flag_detected": red_flag_detected,
        "escalation_required": escalation_required,
        "matched_rules": matched_rules,
        "triggered_escalation_ids": triggered_escalation_ids,
        "decision_status": decision_status,
        "is_clinical_clearance": False,
        "evaluated_at": timestamp,
    }
