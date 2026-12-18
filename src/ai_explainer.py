"""Optional Groq API integration for plain-language instruction explanations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from src.ai_validator import validate_ai_explanation
from src.config import get_groq_api_key, get_groq_model, load_app_config

SYSTEM_PROMPT = """You are an accessibility assistant inside a rules-first first-aid application.
Your ONLY task is to explain the provided approved first-aid instruction in simpler, calmer, easier-to-read language and clarify any difficult terms.

STRICT RULES:
1. Explain ONLY the supplied approved instruction.
2. NEVER add new treatment steps, tools, or clinical actions.
3. NEVER diagnose medical conditions.
4. NEVER prescribe or recommend medications or dosages.
5. NEVER override, contradict, or minimize emergency escalation instructions.
6. Return ONLY a valid JSON object matching this exact structure:
{
  "simplified_explanation": "A short, plain-language restatement of the supplied instruction only.",
  "key_terms": [
    {"term": "Difficult word from the instruction", "meaning": "Brief simple meaning"}
  ],
  "safety_reminder": "Short reminder to follow the original approved instruction."
}
"""


@dataclass
class AIExplanationResult:
    """Result object returned to the UI, supporting graceful fallback."""

    success: bool
    simplified_explanation: Optional[str] = None
    key_terms: list[dict[str, str]] = field(default_factory=list)
    safety_reminder: Optional[str] = None
    model_used: Optional[str] = None
    fallback_reason: Optional[str] = None
    disclaimer: str = (
        "Simplified AI explanation for readability only. "
        "It does not replace the original approved instruction."
    )


class AIExplainer:
    """Groq-powered explanation helper with strict isolation and fallback."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        client: Any = None,
        app_config: Optional[dict[str, Any]] = None,
    ) -> None:
        self.app_config = app_config or load_app_config()
        ai_cfg = self.app_config.get("ai", {})
        self.api_key = api_key if api_key is not None else get_groq_api_key()
        self.model = model or get_groq_model(self.app_config)
        self.timeout_seconds = float(ai_cfg.get("timeout_seconds", 15))
        self.temperature = float(ai_cfg.get("temperature", 0.2))
        self.max_tokens = int(ai_cfg.get("max_tokens", 400))
        self.min_response_chars = int(ai_cfg.get("min_response_chars", 15))
        self.max_response_chars = int(ai_cfg.get("max_response_chars", 1200))
        self._injected_client = client

    def is_configured(self) -> bool:
        """Return True if an injected client or Groq API key is available."""
        return self._injected_client is not None or bool(self.api_key)

    def _get_client(self) -> Any:
        """Instantiate the Groq client lazily so local rules-only runs never fail."""
        if self._injected_client is not None:
            return self._injected_client

        if not self.api_key:
            raise ValueError("GROQ_API_KEY is not configured.")

        try:
            from groq import Groq
        except ImportError as exc:
            raise RuntimeError(
                "The 'groq' Python package is not installed."
            ) from exc

        return Groq(api_key=self.api_key, timeout=self.timeout_seconds)

    def explain_instruction(
        self,
        approved_instruction: str,
        step_title: Optional[str] = None,
        target_language: str = "en",
    ) -> AIExplanationResult:
        """Request a simplified explanation for a single approved instruction.

        Only the minimal instruction text is transmitted; no personal details,
        incident notes, or screening answers are sent to the AI provider.
        """
        if not isinstance(approved_instruction, str) or not approved_instruction.strip():
            return AIExplanationResult(
                success=False,
                fallback_reason="No approved instruction text was provided to explain.",
            )

        if not self.is_configured():
            return AIExplanationResult(
                success=False,
                fallback_reason=(
                    "Optional AI explanations are currently unavailable because no Groq API key "
                    "is configured. Showing the original approved instruction only."
                ),
            )

        language_note = (
            "Write the simplified explanation in simple Urdu script."
            if target_language == "ur"
            else "Write the simplified explanation in simple, plain English."
        )
        title_line = f"Step Title: {step_title.strip()}\n" if step_title else ""
        user_prompt = (
            f"{language_note}\n"
            f"{title_line}"
            f"Approved Instruction to explain:\n\"\"\"{approved_instruction.strip()}\"\"\""
        )

        try:
            client = self._get_client()
            completion = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                response_format={"type": "json_object"},
            )
            raw_content = (
                completion.choices[0].message.content
                if completion and getattr(completion, "choices", None)
                else None
            )
        except TimeoutError:
            return AIExplanationResult(
                success=False,
                model_used=self.model,
                fallback_reason=(
                    "The AI explanation request timed out. Continuing in rules-only mode "
                    "with the original approved instruction."
                ),
            )
        except ConnectionError:
            return AIExplanationResult(
                success=False,
                model_used=self.model,
                fallback_reason=(
                    "Unable to reach the AI service due to a network error. Continuing in "
                    "rules-only mode with the original approved instruction."
                ),
            )
        except Exception as exc:
            error_name = type(exc).__name__
            if "Timeout" in error_name:
                reason = (
                    "The AI service timed out. Continuing in rules-only mode "
                    "with the original approved instruction."
                )
            elif "Connection" in error_name:
                reason = (
                    "Unable to connect to the AI service. Continuing in rules-only mode "
                    "with the original approved instruction."
                )
            elif "NotFound" in error_name or "BadRequest" in error_name:
                reason = (
                    f"The configured AI model ('{self.model}') is unavailable or rejected the "
                    "request. Continuing in rules-only mode."
                )
            elif "Authentication" in error_name:
                reason = (
                    "AI service authentication failed. Verify GROQ_API_KEY configuration. "
                    "Continuing in rules-only mode."
                )
            else:
                reason = (
                    "The optional AI explanation service encountered an error. "
                    "Continuing in rules-only mode with the original approved instruction."
                )
            return AIExplanationResult(
                success=False,
                model_used=self.model,
                fallback_reason=reason,
            )

        validation = validate_ai_explanation(
            raw_content,
            min_chars=self.min_response_chars,
            max_chars=self.max_response_chars,
        )
        if not validation.is_valid:
            return AIExplanationResult(
                success=False,
                model_used=self.model,
                fallback_reason=(
                    f"AI explanation could not be validated ({validation.error}). "
                    "Showing the original approved instruction only."
                ),
            )

        return AIExplanationResult(
            success=True,
            simplified_explanation=validation.simplified_explanation,
            key_terms=validation.key_terms,
            safety_reminder=validation.safety_reminder,
            model_used=self.model,
            fallback_reason=None,
        )
