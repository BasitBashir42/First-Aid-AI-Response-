"""Technical validation for optional AI-generated explanations.

Important:
    Automated text validation verifies response format, length, and basic
    technical guardrails only. It cannot guarantee clinical equivalence.
    Original approved protocol instructions must always remain authoritative
    and visible alongside any AI explanation.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional

# Technical pattern guardrails to catch obvious out-of-scope outputs
# (e.g., medication prescribing or overriding emergency escalation).
PROHIBITED_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(prescribe|prescription|take\s+\d+\s*mg|dosage|antibiotic)\b", re.IGNORECASE),
    re.compile(r"\b(do\s+not\s+call\s+(an\s+)?ambulance|ignore\s+emergency|no\s+need\s+for\s+hospital)\b", re.IGNORECASE),
    re.compile(r"\b(you\s+have\s+been\s+diagnosed|my\s+diagnosis\s+is)\b", re.IGNORECASE),
)


@dataclass
class ValidationResult:
    """Structured result from validating an AI explanation payload."""

    is_valid: bool
    simplified_explanation: Optional[str] = None
    key_terms: list[dict[str, str]] = field(default_factory=list)
    safety_reminder: Optional[str] = None
    error: Optional[str] = None


def _strip_markdown_fences(raw_text: str) -> str:
    """Remove optional ```json ... ``` fences if returned by an LLM."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def validate_ai_explanation(
    raw_response: Any,
    min_chars: int = 15,
    max_chars: int = 1200,
) -> ValidationResult:
    """Validate structured JSON explanation returned by the Groq API."""
    if not isinstance(raw_response, str) or not raw_response.strip():
        return ValidationResult(
            is_valid=False,
            error="AI returned an empty or non-text response.",
        )

    cleaned = _strip_markdown_fences(raw_response)

    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        return ValidationResult(
            is_valid=False,
            error="AI response did not match the required JSON explanation format.",
        )

    if not isinstance(payload, dict):
        return ValidationResult(
            is_valid=False,
            error="AI response JSON root must be an object.",
        )

    explanation = payload.get("simplified_explanation")
    if not isinstance(explanation, str) or not explanation.strip():
        return ValidationResult(
            is_valid=False,
            error="AI response is missing a valid 'simplified_explanation' field.",
        )

    explanation_text = explanation.strip()
    if len(explanation_text) < min_chars:
        return ValidationResult(
            is_valid=False,
            error="AI explanation was too short to be helpful.",
        )

    if len(explanation_text) > max_chars:
        return ValidationResult(
            is_valid=False,
            error="AI explanation exceeded the maximum permitted length.",
        )

    for pattern in PROHIBITED_PATTERNS:
        if pattern.search(explanation_text):
            return ValidationResult(
                is_valid=False,
                error="AI output contained restricted wording outside explanation scope.",
            )

    raw_terms = payload.get("key_terms", [])
    cleaned_terms: list[dict[str, str]] = []
    if isinstance(raw_terms, list):
        for entry in raw_terms[:5]:
            if (
                isinstance(entry, dict)
                and isinstance(entry.get("term"), str)
                and isinstance(entry.get("meaning"), str)
                and entry["term"].strip()
                and entry["meaning"].strip()
            ):
                term_meaning = entry["meaning"].strip()
                if any(p.search(term_meaning) for p in PROHIBITED_PATTERNS):
                    return ValidationResult(
                        is_valid=False,
                        error="AI key-term explanation contained restricted wording.",
                    )
                cleaned_terms.append(
                    {
                        "term": entry["term"].strip(),
                        "meaning": term_meaning,
                    }
                )

    raw_reminder = payload.get("safety_reminder")
    reminder = (
        raw_reminder.strip()
        if isinstance(raw_reminder, str) and raw_reminder.strip()
        else "Follow the original approved instruction above and seek professional emergency care when needed."
    )

    return ValidationResult(
        is_valid=True,
        simplified_explanation=explanation_text,
        key_terms=cleaned_terms,
        safety_reminder=reminder,
        error=None,
    )
