"""Approved step-by-step first-aid guidance retrieval and navigation."""

from __future__ import annotations

from typing import Any

from src.protocol_loader import is_protocol_clinically_approved


def get_approved_instructions(protocol: dict[str, Any]) -> dict[str, Any]:
    """Return ordered approved instructions or fail safely if unreviewed."""
    if not is_protocol_clinically_approved(protocol):
        return {
            "is_available": False,
            "steps": [],
            "total_steps": 0,
            "protocol_language": (
                protocol.get("language", "en") if isinstance(protocol, dict) else "en"
            ),
            "notice": (
                "Instructions cannot be displayed because this protocol has not completed "
                "clinical review."
            ),
        }

    raw_instructions = protocol.get("instructions", [])
    steps: list[dict[str, Any]] = []

    for index, item in enumerate(raw_instructions, start=1):
        if not isinstance(item, dict):
            continue
        body = item.get("instruction")
        if not isinstance(body, str) or not body.strip():
            continue

        step_num = item.get("step_number")
        try:
            parsed_num = int(step_num) if step_num is not None else index
        except (TypeError, ValueError):
            parsed_num = index

        steps.append(
            {
                "step_id": str(item.get("step_id", f"step_{parsed_num}")).strip(),
                "step_number": parsed_num,
                "title": str(item.get("title", f"Step {parsed_num}")).strip(),
                "instruction": body.strip(),
                "caution": str(item.get("caution", "")).strip(),
            }
        )

    steps.sort(key=lambda s: s["step_number"])

    if not steps:
        return {
            "is_available": False,
            "steps": [],
            "total_steps": 0,
            "protocol_language": str(protocol.get("language", "en")),
            "notice": "No valid approved instruction steps are available in this protocol.",
        }

    return {
        "is_available": True,
        "steps": steps,
        "total_steps": len(steps),
        "protocol_language": str(protocol.get("language", "en")),
        "notice": None,
    }


def clamp_step_index(current_index: int, total_steps: int) -> int:
    """Ensure the active step index stays within valid bounds."""
    if total_steps <= 0:
        return 0
    return max(0, min(current_index, total_steps - 1))


def get_step_by_index(steps: list[dict[str, Any]], index: int) -> dict[str, Any] | None:
    """Safely retrieve a step dictionary by zero-based index."""
    if not steps:
        return None
    safe_idx = clamp_step_index(index, len(steps))
    return steps[safe_idx]
