"""Automated tests for src/incident_summary.py."""

from __future__ import annotations

import json
from pathlib import Path

from src.guidance import get_approved_instructions
from src.incident_summary import generate_incident_summary
from src.rules_engine import evaluate_screening
from src.screening import get_screening_questions

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "test_protocol.json"


def _load_fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_generate_incident_summary_with_partial_answers() -> None:
    protocol = _load_fixture()
    questions = get_screening_questions(protocol)
    answers = {"q_alpha": "yes", "q_beta": None}
    evaluation = evaluate_screening(protocol, answers)
    guidance = get_approved_instructions(protocol)

    summary = generate_incident_summary(
        emergency_category=protocol["name"],
        protocol_metadata=protocol,
        incident_details={
            "approximate_time_of_incident": "5 minutes ago",
            "location_landmark": "",
            "general_observations": "Synthetic bystander note.",
        },
        screening_questions=questions,
        screening_answers=answers,
        evaluation_result=evaluation,
        displayed_instructions=[guidance["steps"][0]],
        incident_started_at="2026-01-01 10:00:00 UTC",
    )

    assert summary["emergency_category"] == "Synthetic Test Scenario"
    assert summary["escalation_required"] is True
    assert "Synthetic Warning Sign Alpha" in summary["detected_warning_signs"]
    assert summary["incident_details"]["location_landmark"] == "Not provided"

    answers_by_id = {item["question_id"]: item["answer"] for item in summary["screening_responses"]}
    assert answers_by_id["q_alpha"] == "Yes"
    assert answers_by_id["q_beta"] == "Unanswered"
    assert answers_by_id["q_gamma"] == "Unanswered"

    plain_text = summary["plain_text"]
    assert "FIRST-AID INCIDENT HANDOFF SUMMARY" in plain_text
    assert "DETECTED: Synthetic Warning Sign Alpha" in plain_text
    assert "Step 1: Synthetic Step One" in plain_text
    assert "not a medical diagnosis" in plain_text.lower()


def test_generate_incident_summary_handles_empty_session() -> None:
    summary = generate_incident_summary(emergency_category=None)

    assert summary["emergency_category"] == "Not selected"
    assert summary["escalation_required"] is False
    assert summary["screening_responses"] == []
    assert "Not provided" in summary["plain_text"]
