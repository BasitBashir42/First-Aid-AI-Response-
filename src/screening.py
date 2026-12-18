"""Screening question retrieval, normalization, and session-state management."""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any, Optional

from src.protocol_loader import is_protocol_clinically_approved

SUPPORTED_QUESTION_TYPES: set[str] = {"yes_no", "single_choice"}
SCREENING_STATE_KEY = "screening_responses"


def get_screening_questions(protocol: dict[str, Any]) -> list[dict[str, Any]]:
    """Return validated screening questions from an approved protocol only."""
    if not is_protocol_clinically_approved(protocol):
        return []

    raw_questions = protocol.get("screening_questions", [])
    valid_questions: list[dict[str, Any]] = []

    for item in raw_questions:
        if not isinstance(item, dict):
            continue
        qid = item.get("question_id")
        text = item.get("text")
        qtype = item.get("type", "yes_no")

        if not isinstance(qid, str) or not qid.strip():
            continue
        if not isinstance(text, str) or not text.strip():
            continue
        if qtype not in SUPPORTED_QUESTION_TYPES:
            continue

        options = item.get("options")
        if qtype == "yes_no":
            options = ["yes", "no"]
        elif not isinstance(options, list) or not options:
            continue

        valid_questions.append(
            {
                "question_id": qid.strip(),
                "text": text.strip(),
                "type": qtype,
                "options": [str(opt).strip().lower() for opt in options],
                "required": bool(item.get("required", True)),
                "help_text": str(item.get("help_text", "")).strip(),
            }
        )

    return valid_questions


def normalize_response(question: dict[str, Any], raw_value: Any) -> tuple[Optional[str], bool]:
    """Normalize a raw user input for a screening question.

    Returns:
        Tuple of (normalized_value, is_valid).
        Unanswered values return (None, True).
        Invalid values return (None, False).
    """
    if raw_value is None:
        return None, True

    qtype = question.get("type", "yes_no")

    if isinstance(raw_value, bool) and qtype == "yes_no":
        return ("yes" if raw_value else "no"), True

    if isinstance(raw_value, str):
        cleaned = raw_value.strip().lower()
        if cleaned in ("", "not answered", "unanswered", "none", "select..."):
            return None, True

        if qtype == "yes_no":
            if cleaned in ("yes", "y", "true"):
                return "yes", True
            if cleaned in ("no", "n", "false"):
                return "no", True
            return None, False

        allowed_options = [str(opt).strip().lower() for opt in question.get("options", [])]
        if cleaned in allowed_options:
            return cleaned, True
        return None, False

    return None, False


def collect_structured_responses(
    questions: list[dict[str, Any]],
    raw_responses: dict[str, Any],
) -> dict[str, Any]:
    """Validate and structure screening answers for the deterministic rules engine."""
    answers: dict[str, Optional[str]] = {}
    unanswered_ids: list[str] = []
    invalid_ids: list[str] = []
    answered_count = 0

    for question in questions:
        qid = question["question_id"]
        raw_val = raw_responses.get(qid)
        normalized, is_valid = normalize_response(question, raw_val)

        if not is_valid:
            invalid_ids.append(qid)
            answers[qid] = None
            unanswered_ids.append(qid)
            continue

        answers[qid] = normalized
        if normalized is None:
            unanswered_ids.append(qid)
        else:
            answered_count += 1

    required_unanswered = [
        q["question_id"]
        for q in questions
        if q.get("required", True) and answers.get(q["question_id"]) is None
    ]

    return {
        "answers": answers,
        "answered_count": answered_count,
        "total_questions": len(questions),
        "unanswered_ids": unanswered_ids,
        "required_unanswered_ids": required_unanswered,
        "invalid_ids": invalid_ids,
        "is_complete": len(required_unanswered) == 0 and len(invalid_ids) == 0,
    }


def init_screening_state(state: MutableMapping[str, Any]) -> None:
    """Initialize screening dictionary inside session state if absent."""
    if SCREENING_STATE_KEY not in state or not isinstance(state[SCREENING_STATE_KEY], dict):
        state[SCREENING_STATE_KEY] = {}


def save_screening_response(
    state: MutableMapping[str, Any], question_id: str, value: Any
) -> None:
    """Persist a single screening answer into session state."""
    init_screening_state(state)
    state[SCREENING_STATE_KEY][question_id] = value


def clear_screening_state(state: MutableMapping[str, Any]) -> None:
    """Clear all stored screening responses from session state."""
    state[SCREENING_STATE_KEY] = {}
