"""Automated tests for src/screening.py."""

from __future__ import annotations

import json
from pathlib import Path

from src.screening import (
    SCREENING_STATE_KEY,
    clear_screening_state,
    collect_structured_responses,
    get_screening_questions,
    init_screening_state,
    normalize_response,
    save_screening_response,
)

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "test_protocol.json"


def _load_fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_get_screening_questions_from_approved_fixture() -> None:
    protocol = _load_fixture()
    questions = get_screening_questions(protocol)

    assert len(questions) == 3
    assert questions[0]["question_id"] == "q_alpha"
    assert questions[0]["type"] == "yes_no"
    assert questions[2]["type"] == "single_choice"


def test_get_screening_questions_blocked_for_unreviewed_protocol() -> None:
    protocol = _load_fixture()
    protocol["clinical_review"]["reviewed"] = False

    assert get_screening_questions(protocol) == []


def test_normalize_yes_no_and_invalid_responses() -> None:
    question = {"question_id": "q_alpha", "type": "yes_no", "options": ["yes", "no"]}

    assert normalize_response(question, "Yes") == ("yes", True)
    assert normalize_response(question, "NO") == ("no", True)
    assert normalize_response(question, True) == ("yes", True)
    assert normalize_response(question, "Not answered") == (None, True)
    assert normalize_response(question, "maybe") == (None, False)


def test_collect_structured_responses_tracks_unanswered_and_invalid() -> None:
    protocol = _load_fixture()
    questions = get_screening_questions(protocol)

    raw = {
        "q_alpha": "Yes",
        "q_beta": None,
        "q_gamma": "invalid_option",
    }
    structured = collect_structured_responses(questions, raw)

    assert structured["answers"]["q_alpha"] == "yes"
    assert structured["answers"]["q_beta"] is None
    assert structured["answers"]["q_gamma"] is None
    assert "q_beta" in structured["required_unanswered_ids"]
    assert "q_gamma" in structured["invalid_ids"]
    assert structured["is_complete"] is False


def test_session_state_helpers() -> None:
    fake_state: dict = {}
    init_screening_state(fake_state)
    assert fake_state[SCREENING_STATE_KEY] == {}

    save_screening_response(fake_state, "q_alpha", "yes")
    assert fake_state[SCREENING_STATE_KEY]["q_alpha"] == "yes"

    clear_screening_state(fake_state)
    assert fake_state[SCREENING_STATE_KEY] == {}
