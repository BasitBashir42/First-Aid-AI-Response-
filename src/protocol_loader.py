"""Protocol loader, schema validator, and clinical approval gatekeeper."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from src.config import (
    PROTOCOLS_DIR,
    get_approved_content_status,
    get_supported_protocol_versions,
)

REQUIRED_PROTOCOL_FIELDS: set[str] = {
    "protocol_id",
    "name",
    "version",
    "language",
    "content_status",
    "clinical_review",
    "sources",
    "screening_questions",
    "red_flags",
    "instructions",
    "escalation",
}

REQUIRED_LIST_FIELDS: tuple[str, ...] = (
    "sources",
    "screening_questions",
    "red_flags",
    "instructions",
    "escalation",
)


@dataclass
class ProtocolLoadResult:
    """Structured outcome from loading and validating a single protocol."""

    protocol_id: str
    name: str
    protocol: Optional[dict[str, Any]]
    is_valid_schema: bool
    is_clinically_approved: bool
    status_code: str
    error_message: Optional[str] = None
    file_path: Optional[Path] = None


def is_protocol_clinically_approved(
    protocol: Any,
    approved_status: Optional[str] = None,
) -> bool:
    """Check whether a protocol has completed clinical review and contains instructions."""
    if not isinstance(protocol, dict):
        return False

    required_status = approved_status or get_approved_content_status()
    if protocol.get("content_status") != required_status:
        return False

    clinical_review = protocol.get("clinical_review")
    if not isinstance(clinical_review, dict):
        return False

    if clinical_review.get("reviewed") is not True:
        return False

    reviewer = clinical_review.get("reviewer")
    review_date = clinical_review.get("review_date")
    if not isinstance(reviewer, str) or not reviewer.strip():
        return False
    if not isinstance(review_date, str) or not review_date.strip():
        return False

    # A clinically approved protocol must contain at least one approved instruction.
    instructions = protocol.get("instructions")
    if not isinstance(instructions, list) or len(instructions) == 0:
        return False

    return True


class ProtocolLoader:
    """Loads JSON protocols from disk and enforces schema, version, and review checks."""

    def __init__(
        self,
        protocols_dir: Optional[Path] = None,
        supported_versions: Optional[set[str]] = None,
        approved_status: Optional[str] = None,
    ) -> None:
        self.protocols_dir = protocols_dir or PROTOCOLS_DIR
        self.supported_versions = supported_versions or get_supported_protocol_versions()
        self.approved_status = approved_status or get_approved_content_status()

    def validate_protocol_schema(self, data: Any) -> tuple[bool, str, Optional[str]]:
        """Validate required fields, basic data types, and supported protocol version.

        Returns:
            Tuple of (is_valid, status_code, error_message).
        """
        if not isinstance(data, dict):
            return False, "invalid_schema", "Protocol root must be a JSON object."

        missing_fields = sorted(REQUIRED_PROTOCOL_FIELDS - set(data.keys()))
        if missing_fields:
            return (
                False,
                "invalid_schema",
                f"Protocol is missing required field(s): {', '.join(missing_fields)}.",
            )

        for str_field in ("protocol_id", "name", "version", "language", "content_status"):
            val = data.get(str_field)
            if not isinstance(val, str) or not val.strip():
                return (
                    False,
                    "invalid_schema",
                    f"Field '{str_field}' must be a non-empty string.",
                )

        version = data["version"].strip()
        if version not in self.supported_versions:
            supported_str = ", ".join(sorted(self.supported_versions))
            return (
                False,
                "unsupported_version",
                f"Unsupported protocol version '{version}'. Supported version(s): {supported_str}.",
            )

        clinical_review = data.get("clinical_review")
        if not isinstance(clinical_review, dict) or not isinstance(
            clinical_review.get("reviewed"), bool
        ):
            return (
                False,
                "invalid_schema",
                "Field 'clinical_review' must be an object with a boolean 'reviewed' flag.",
            )

        for list_field in REQUIRED_LIST_FIELDS:
            if not isinstance(data.get(list_field), list):
                return (
                    False,
                    "invalid_schema",
                    f"Field '{list_field}' must be a list.",
                )

        return True, "valid_schema", None

    def load_protocol_from_file(self, file_path: Path) -> ProtocolLoadResult:
        """Load and validate a protocol JSON file."""
        fallback_id = file_path.stem

        if not file_path.exists():
            return ProtocolLoadResult(
                protocol_id=fallback_id,
                name=fallback_id.replace("_", " ").title(),
                protocol=None,
                is_valid_schema=False,
                is_clinically_approved=False,
                status_code="not_found",
                error_message=f"Protocol file not found: {file_path.name}",
                file_path=file_path,
            )

        try:
            with file_path.open("r", encoding="utf-8") as handle:
                raw_data = json.load(handle)
        except json.JSONDecodeError as exc:
            return ProtocolLoadResult(
                protocol_id=fallback_id,
                name=fallback_id.replace("_", " ").title(),
                protocol=None,
                is_valid_schema=False,
                is_clinically_approved=False,
                status_code="invalid_json",
                error_message=f"Invalid JSON syntax in {file_path.name}: {exc.msg}",
                file_path=file_path,
            )
        except OSError as exc:
            return ProtocolLoadResult(
                protocol_id=fallback_id,
                name=fallback_id.replace("_", " ").title(),
                protocol=None,
                is_valid_schema=False,
                is_clinically_approved=False,
                status_code="read_error",
                error_message=f"Could not read protocol file {file_path.name}: {exc}",
                file_path=file_path,
            )

        is_valid, schema_status, error_msg = self.validate_protocol_schema(raw_data)
        if not is_valid:
            name_val = (
                raw_data.get("name")
                if isinstance(raw_data, dict) and isinstance(raw_data.get("name"), str)
                else fallback_id.replace("_", " ").title()
            )
            pid_val = (
                raw_data.get("protocol_id")
                if isinstance(raw_data, dict) and isinstance(raw_data.get("protocol_id"), str)
                else fallback_id
            )
            return ProtocolLoadResult(
                protocol_id=pid_val,
                name=name_val,
                protocol=None,
                is_valid_schema=False,
                is_clinically_approved=False,
                status_code=schema_status,
                error_message=error_msg,
                file_path=file_path,
            )

        approved = is_protocol_clinically_approved(
            raw_data, approved_status=self.approved_status
        )
        if not approved:
            return ProtocolLoadResult(
                protocol_id=raw_data["protocol_id"],
                name=raw_data["name"],
                protocol=raw_data,
                is_valid_schema=True,
                is_clinically_approved=False,
                status_code="unreviewed",
                error_message=(
                    f"Protocol '{raw_data['name']}' has not completed clinical review "
                    "and cannot be activated for first-aid guidance."
                ),
                file_path=file_path,
            )

        return ProtocolLoadResult(
            protocol_id=raw_data["protocol_id"],
            name=raw_data["name"],
            protocol=raw_data,
            is_valid_schema=True,
            is_clinically_approved=True,
            status_code="approved",
            error_message=None,
            file_path=file_path,
        )

    def load_protocol_by_id(self, protocol_id: str) -> ProtocolLoadResult:
        """Retrieve a protocol by its identifier."""
        cleaned_id = protocol_id.strip()
        direct_path = self.protocols_dir / f"{cleaned_id}.json"
        if direct_path.exists():
            return self.load_protocol_from_file(direct_path)

        # Fallback scan if filename differs from protocol_id
        if self.protocols_dir.exists():
            for candidate in sorted(self.protocols_dir.glob("*.json")):
                result = self.load_protocol_from_file(candidate)
                if result.protocol_id == cleaned_id:
                    return result

        return ProtocolLoadResult(
            protocol_id=cleaned_id,
            name=cleaned_id.replace("_", " ").title(),
            protocol=None,
            is_valid_schema=False,
            is_clinically_approved=False,
            status_code="not_found",
            error_message=f"No protocol found for category '{cleaned_id}'.",
            file_path=direct_path,
        )

    def list_available_protocols(self) -> list[ProtocolLoadResult]:
        """List all protocol JSON files found in the protocols directory."""
        if not self.protocols_dir.exists():
            return []

        results: list[ProtocolLoadResult] = []
        for json_file in sorted(self.protocols_dir.glob("*.json")):
            results.append(self.load_protocol_from_file(json_file))

        return sorted(results, key=lambda item: item.name.lower())
