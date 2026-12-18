"""Automated tests for src/ai_explainer.py and src/ai_validator.py."""

from __future__ import annotations

import json
from types import SimpleNamespace

from src.ai_explainer import AIExplainer
from src.ai_validator import validate_ai_explanation


class _MockCompletions:
    def __init__(self, response_text: str | None = None, raise_exc: Exception | None = None) -> None:
        self._response_text = response_text
        self._raise_exc = raise_exc

    def create(self, **kwargs):  # noqa: ANN003, ANN201
        if self._raise_exc is not None:
            raise self._raise_exc
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=self._response_text)
                )
            ]
        )


class _MockGroqClient:
    def __init__(self, response_text: str | None = None, raise_exc: Exception | None = None) -> None:
        self.chat = SimpleNamespace(
            completions=_MockCompletions(response_text=response_text, raise_exc=raise_exc)
        )


def test_valid_ai_explanation_is_parsed_and_returned() -> None:
    valid_json = json.dumps(
        {
            "simplified_explanation": "Follow the first step slowly and make sure the area is clear.",
            "key_terms": [
                {"term": "surroundings", "meaning": "the area around you"}
            ],
            "safety_reminder": "Always follow the original approved instruction.",
        }
    )
    explainer = AIExplainer(api_key="", client=_MockGroqClient(response_text=valid_json))
    result = explainer.explain_instruction(
        approved_instruction="Perform synthetic placeholder action one carefully and verify surroundings.",
        step_title="Synthetic Step One",
    )

    assert result.success is True
    assert "area is clear" in (result.simplified_explanation or "")
    assert len(result.key_terms) == 1
    assert result.fallback_reason is None


def test_missing_api_key_falls_back_gracefully() -> None:
    explainer = AIExplainer(api_key="", client=None)
    result = explainer.explain_instruction("Perform synthetic placeholder action one.")

    assert result.success is False
    assert result.simplified_explanation is None
    assert "not configured" in (result.fallback_reason or "").lower()


def test_timeout_error_triggers_rules_only_fallback() -> None:
    explainer = AIExplainer(
        api_key="",
        client=_MockGroqClient(raise_exc=TimeoutError("Request timed out")),
    )
    result = explainer.explain_instruction("Perform synthetic placeholder action one.")

    assert result.success is False
    assert "timed out" in (result.fallback_reason or "").lower()


def test_connection_error_triggers_rules_only_fallback() -> None:
    explainer = AIExplainer(
        api_key="",
        client=_MockGroqClient(raise_exc=ConnectionError("Network unreachable")),
    )
    result = explainer.explain_instruction("Perform synthetic placeholder action one.")

    assert result.success is False
    assert "network" in (result.fallback_reason or "").lower()


def test_malformed_json_response_rejected_by_validator() -> None:
    explainer = AIExplainer(
        api_key="",
        client=_MockGroqClient(response_text="This is plain unstructured text, not JSON."),
    )
    result = explainer.explain_instruction("Perform synthetic placeholder action one.")

    assert result.success is False
    assert "could not be validated" in (result.fallback_reason or "").lower()


def test_validator_rejects_prohibited_prescribing_or_escalation_override() -> None:
    prescribing_payload = json.dumps(
        {
            "simplified_explanation": "You should take 500 mg of an antibiotic right away.",
            "key_terms": [],
            "safety_reminder": "Follow instructions.",
        }
    )
    res_rx = validate_ai_explanation(prescribing_payload)
    assert res_rx.is_valid is False

    override_payload = json.dumps(
        {
            "simplified_explanation": "There is no need for hospital care, do not call an ambulance.",
            "key_terms": [],
            "safety_reminder": "Follow instructions.",
        }
    )
    res_override = validate_ai_explanation(override_payload)
    assert res_override.is_valid is False


def test_validator_enforces_length_bounds() -> None:
    too_short = json.dumps({"simplified_explanation": "Short."})
    assert validate_ai_explanation(too_short, min_chars=15).is_valid is False

    too_long = json.dumps({"simplified_explanation": "A" * 1300})
    assert validate_ai_explanation(too_long, max_chars=1200).is_valid is False
