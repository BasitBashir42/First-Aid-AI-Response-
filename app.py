"""Main Streamlit application for First-Aid AI Response."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import streamlit as st

from src.ai_explainer import AIExplainer
from src.config import load_app_config
from src.emergency_contacts import get_verified_enabled_contacts
from src.escalation import build_escalation_package
from src.guidance import clamp_step_index, get_approved_instructions, get_step_by_index
from src.incident_summary import generate_incident_summary
from src.language_manager import LanguageManager
from src.protocol_loader import ProtocolLoader, ProtocolLoadResult
from src.rules_engine import evaluate_screening
from src.screening import (
    SCREENING_STATE_KEY,
    clear_screening_state,
    collect_structured_responses,
    get_screening_questions,
    init_screening_state,
)

APP_CONFIG = load_app_config()
LANG_MANAGER = LanguageManager(default_language=APP_CONFIG.get("default_language", "en"))
PROTOCOL_LOADER = ProtocolLoader()

SECTION_KEYS: tuple[str, ...] = (
    "nav_home",
    "nav_select",
    "nav_screening",
    "nav_guidance",
    "nav_ai",
    "nav_summary",
    "nav_about",
)


def init_session_state() -> None:
    """Initialize all required Streamlit session-state keys safely."""
    defaults: dict[str, Any] = {
        "ui_language": APP_CONFIG.get("default_language", "en"),
        "active_section": "nav_home",
        "selected_protocol_id": None,
        "session_started_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        SCREENING_STATE_KEY: {},
        "evaluation_result": None,
        "current_step_index": 0,
        "viewed_step_ids": [],
        "ai_explanations_cache": {},
        "incident_details": {
            "approximate_time_of_incident": "",
            "location_landmark": "",
            "general_observations": "",
        },
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    init_screening_state(st.session_state)


def reset_session() -> None:
    """Clear active emergency workflow state while preserving UI language preference."""
    current_lang = st.session_state.get("ui_language", "en")
    st.session_state["selected_protocol_id"] = None
    st.session_state["session_started_at"] = datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )
    clear_screening_state(st.session_state)
    st.session_state["evaluation_result"] = None
    st.session_state["current_step_index"] = 0
    st.session_state["viewed_step_ids"] = []
    st.session_state["ai_explanations_cache"] = {}
    st.session_state["incident_details"] = {
        "approximate_time_of_incident": "",
        "location_landmark": "",
        "general_observations": "",
    }
    st.session_state["active_section"] = "nav_home"
    st.session_state["ui_language"] = current_lang


def get_selected_protocol_result() -> Optional[ProtocolLoadResult]:
    """Load the currently selected protocol fresh via ProtocolLoader."""
    protocol_id = st.session_state.get("selected_protocol_id")
    if not protocol_id:
        return None
    return PROTOCOL_LOADER.load_protocol_by_id(protocol_id)


def render_emergency_banner(lang: str) -> None:
    """Render the persistent emergency contact banner visible on every screen."""
    contacts_info = get_verified_enabled_contacts()
    title = LANG_MANAGER.get_text("emergency_banner_title", lang)

    if contacts_info["has_verified_contacts"]:
        parts = [
            f"**{c['service_name']}: {c['contact_number']}** ({c['geographical_coverage']})"
            for c in contacts_info["verified_contacts"]
        ]
        banner_body = " | ".join(parts)
        st.error(f"🚨 **{title}:** {banner_body}")
    else:
        notice = LANG_MANAGER.get_text("emergency_banner_unverified", lang)
        st.warning(f"🚨 **{title}:** {notice}")


def render_escalation_alert(
    protocol: dict[str, Any], evaluation_result: Optional[dict[str, Any]]
) -> None:
    """Display prominent high-priority warnings whenever rules require escalation."""
    if not evaluation_result or not evaluation_result.get("escalation_required"):
        return

    package = build_escalation_package(protocol, evaluation_result)
    st.error("🚨 **URGENT EMERGENCY ESCALATION REQUIRED**")

    if package["matched_red_flags"]:
        flags_text = ", ".join(r["label"] for r in package["matched_red_flags"])
        st.markdown(f"**Configured Warning Sign(s) Detected:** {flags_text}")

    for msg in package["messages"]:
        st.markdown(f"**{msg['title']}:** {msg['message']}")

    if package["contacts_available"]:
        for contact in package["verified_contacts"]:
            st.markdown(
                f"- **{contact['service_name']}**: `{contact['contact_number']}` "
                f"({contact['geographical_coverage']})"
            )
    else:
        st.info(package["fallback_contact_notice"])


def render_unreviewed_protocol_notice(result: ProtocolLoadResult, lang: str) -> None:
    """Fail safely when a selected protocol lacks clinical approval."""
    title = LANG_MANAGER.get_text("protocol_unavailable_title", lang)
    body = LANG_MANAGER.get_text("protocol_unavailable_body", lang)

    st.error(f"**{result.name} — {title}**")
    st.write(body)
    st.caption(
        f"Status code: `{result.status_code}` | "
        f"Details: {result.error_message or 'Clinical approval required.'}"
    )


def render_home_section(lang: str) -> None:
    """Section 1: Home / Emergency Dashboard."""
    st.header(LANG_MANAGER.get_text("app_title", lang))
    st.subheader(LANG_MANAGER.get_text("app_subtitle", lang))

    st.markdown(
        """
This application follows a **Rules-First Hybrid Architecture**:
1. **Verified First-Aid Protocols** stored in structured JSON files.
2. **Deterministic Python Safety Engine** for screening and red-flag detection.
3. **Approved Step-by-Step Guidance** that remains authoritative and unaltered.
4. **Optional Groq AI Explanations** strictly limited to plain-language clarification.
        """
    )

    protocols = PROTOCOL_LOADER.list_available_protocols()
    col1, col2, col3 = st.columns(3)
    approved_count = sum(1 for p in protocols if p.is_clinically_approved)
    pending_count = sum(1 for p in protocols if p.status_code == "unreviewed")
    contacts_info = get_verified_enabled_contacts()

    col1.metric("Configured Protocols", len(protocols))
    col2.metric("Clinically Approved", approved_count)
    col3.metric("Verified Emergency Contacts", len(contacts_info["verified_contacts"]))

    if pending_count > 0:
        st.info(
            f"{pending_count} protocol template(s) are loaded in draft status pending clinical "
            "review. Unreviewed protocols are safely locked until reviewed by a qualified professional."
        )

    ai_explainer = AIExplainer(app_config=APP_CONFIG)
    if ai_explainer.is_configured():
        st.success("Optional Groq AI Explanations: Configured (rules engine remains authoritative).")
    else:
        st.info(
            "Optional Groq AI Explanations: Not configured. Application is running in **Rules-Only Mode**."
        )

    if st.button("Proceed to Emergency Selection", type="primary"):
        st.session_state["active_section"] = "nav_select"
        st.rerun()


def render_selection_section(lang: str) -> None:
    """Section 2: Emergency Selection."""
    st.header(LANG_MANAGER.get_text("nav_select", lang))
    st.write("Choose an emergency category below to check protocol availability and begin.")

    protocols = PROTOCOL_LOADER.list_available_protocols()
    if not protocols:
        st.error("No protocol files were found in `data/protocols/`.")
        return

    for proto_res in protocols:
        with st.container(border=True):
            cols = st.columns([3, 2, 1])
            cols[0].markdown(f"### {proto_res.name}")
            cols[0].caption(f"Protocol ID: `{proto_res.protocol_id}`")

            if proto_res.is_clinically_approved:
                cols[1].success("Clinically Approved")
            elif proto_res.status_code == "unreviewed":
                cols[1].warning("Pending Clinical Review")
            else:
                cols[1].error(f"Unavailable ({proto_res.status_code})")

            is_selected = st.session_state.get("selected_protocol_id") == proto_res.protocol_id
            btn_label = "Selected" if is_selected else "Select"
            if cols[2].button(
                btn_label,
                key=f"select_{proto_res.protocol_id}",
                type="primary" if is_selected else "secondary",
                use_container_width=True,
            ):
                if st.session_state.get("selected_protocol_id") != proto_res.protocol_id:
                    clear_screening_state(st.session_state)
                    st.session_state["evaluation_result"] = None
                    st.session_state["current_step_index"] = 0
                    st.session_state["viewed_step_ids"] = []
                    st.session_state["ai_explanations_cache"] = {}
                st.session_state["selected_protocol_id"] = proto_res.protocol_id
                st.session_state["active_section"] = "nav_screening"
                st.rerun()


def render_screening_section(lang: str) -> None:
    """Section 3: Quick Safety Screening."""
    st.header(LANG_MANAGER.get_text("nav_screening", lang))
    result = get_selected_protocol_result()

    if result is None:
        st.info("Please select an emergency category first.")
        return

    if not result.is_clinically_approved or result.protocol is None:
        render_unreviewed_protocol_notice(result, lang)
        return

    protocol = result.protocol
    if not LANG_MANAGER.is_clinical_translation_available(protocol, lang):
        st.info(
            LANG_MANAGER.get_text(
                "clinical_language_notice",
                lang,
                protocol_lang=protocol.get("language", "en"),
                ui_lang=lang,
            )
        )

    questions = get_screening_questions(protocol)
    if not questions:
        st.info("No screening questions are configured for this approved protocol.")
        return

    st.write(f"Answering screening questions for **{result.name}**:")
    raw_answers: dict[str, Any] = dict(st.session_state.get(SCREENING_STATE_KEY, {}))

    for question in questions:
        qid = question["question_id"]
        current_val = raw_answers.get(qid)

        if question["type"] == "yes_no":
            options = ["Not answered", "Yes", "No"]
            default_idx = 0
            if current_val == "yes":
                default_idx = 1
            elif current_val == "no":
                default_idx = 2

            choice = st.radio(
                question["text"],
                options=options,
                index=default_idx,
                horizontal=True,
                help=question.get("help_text") or None,
                key=f"screening_widget_{qid}",
            )
            raw_answers[qid] = None if choice == "Not answered" else choice.lower()
        else:
            options = ["Not answered"] + [opt.title() for opt in question["options"]]
            default_idx = 0
            if isinstance(current_val, str):
                for idx, opt in enumerate(options[1:], start=1):
                    if opt.lower() == current_val.lower():
                        default_idx = idx
                        break
            choice = st.selectbox(
                question["text"],
                options=options,
                index=default_idx,
                help=question.get("help_text") or None,
                key=f"screening_widget_{qid}",
            )
            raw_answers[qid] = None if choice == "Not answered" else choice.lower()

    st.session_state[SCREENING_STATE_KEY] = raw_answers

    if st.button("Evaluate Screening Responses", type="primary"):
        structured = collect_structured_responses(questions, raw_answers)
        evaluation = evaluate_screening(protocol, structured["answers"])
        st.session_state["evaluation_result"] = evaluation

    evaluation = st.session_state.get("evaluation_result")
    if evaluation:
        st.divider()
        if evaluation["red_flag_detected"]:
            render_escalation_alert(protocol, evaluation)
        else:
            st.success("No configured red flags were triggered by your current answers.")
            st.caption(LANG_MANAGER.get_text("non_clearance_notice", lang))

        if st.button("Continue to First-Aid Guidance"):
            st.session_state["active_section"] = "nav_guidance"
            st.rerun()


def render_guidance_section(lang: str) -> None:
    """Section 4: Approved Step-by-Step First-Aid Guidance."""
    st.header(LANG_MANAGER.get_text("nav_guidance", lang))
    result = get_selected_protocol_result()

    if result is None:
        st.info("Please select an emergency category first.")
        return

    if not result.is_clinically_approved or result.protocol is None:
        render_unreviewed_protocol_notice(result, lang)
        return

    protocol = result.protocol
    render_escalation_alert(protocol, st.session_state.get("evaluation_result"))

    guidance_data = get_approved_instructions(protocol)
    if not guidance_data["is_available"]:
        st.warning(guidance_data["notice"])
        return

    steps = guidance_data["steps"]
    total_steps = guidance_data["total_steps"]
    current_idx = clamp_step_index(st.session_state.get("current_step_index", 0), total_steps)
    st.session_state["current_step_index"] = current_idx

    active_step = get_step_by_index(steps, current_idx)
    if active_step is None:
        return

    if active_step["step_id"] not in st.session_state["viewed_step_ids"]:
        st.session_state["viewed_step_ids"].append(active_step["step_id"])

    st.progress((current_idx + 1) / total_steps, text=f"Step {current_idx + 1} of {total_steps}")

    with st.container(border=True):
        st.markdown(f"### Step {active_step['step_number']}: {active_step['title']}")
        st.markdown(active_step["instruction"])
        if active_step.get("caution"):
            st.warning(f"**Caution:** {active_step['caution']}")
        st.caption("Source: Clinically approved protocol instruction (authoritative).")

    nav_cols = st.columns([1, 1, 2])
    if nav_cols[0].button("Previous Step", disabled=(current_idx == 0), use_container_width=True):
        st.session_state["current_step_index"] = clamp_step_index(current_idx - 1, total_steps)
        st.rerun()

    if nav_cols[1].button(
        "Next Step", disabled=(current_idx >= total_steps - 1), use_container_width=True
    ):
        st.session_state["current_step_index"] = clamp_step_index(current_idx + 1, total_steps)
        st.rerun()

    if nav_cols[2].button("Need a Simpler Explanation? (Optional AI)", use_container_width=True):
        st.session_state["active_section"] = "nav_ai"
        st.rerun()

    with st.expander("View All Approved Steps"):
        for step in steps:
            st.markdown(f"**Step {step['step_number']} — {step['title']}**")
            st.write(step["instruction"])


def render_ai_section(lang: str) -> None:
    """Section 5: Optional Groq AI Plain-Language Explanation."""
    st.header(LANG_MANAGER.get_text("nav_ai", lang))
    result = get_selected_protocol_result()

    if result is None:
        st.info("Please select an emergency category first.")
        return

    if not result.is_clinically_approved or result.protocol is None:
        render_unreviewed_protocol_notice(result, lang)
        return

    protocol = result.protocol
    render_escalation_alert(protocol, st.session_state.get("evaluation_result"))

    guidance_data = get_approved_instructions(protocol)
    if not guidance_data["is_available"]:
        st.warning(guidance_data["notice"])
        return

    steps = guidance_data["steps"]
    step_labels = [f"Step {s['step_number']}: {s['title']}" for s in steps]
    default_idx = clamp_step_index(st.session_state.get("current_step_index", 0), len(steps))
    selected_label = st.selectbox("Select an approved instruction to simplify:", step_labels, index=default_idx)
    selected_step = steps[step_labels.index(selected_label)]

    # Always keep the original approved instruction visible and authoritative.
    with st.container(border=True):
        st.markdown("#### Original Approved Instruction (Authoritative)")
        st.markdown(f"**Step {selected_step['step_number']}: {selected_step['title']}**")
        st.write(selected_step["instruction"])

    cache_key = f"{protocol['protocol_id']}:{selected_step['step_id']}:{lang}"
    if st.button("Generate Simplified AI Explanation", type="primary"):
        explainer = AIExplainer(app_config=APP_CONFIG)
        with st.spinner("Requesting simplified explanation from Groq AI..."):
            ai_result = explainer.explain_instruction(
                approved_instruction=selected_step["instruction"],
                step_title=selected_step["title"],
                target_language=lang,
            )
        st.session_state["ai_explanations_cache"][cache_key] = ai_result

    cached_result = st.session_state["ai_explanations_cache"].get(cache_key)
    if cached_result is not None:
        if cached_result.success:
            st.info(
                f"**Simplified Explanation (AI-Assisted — Not a Replacement for Approved Guidance)**\n\n"
                f"{cached_result.simplified_explanation}"
            )
            if cached_result.key_terms:
                st.markdown("**Key Terms Clarified:**")
                for term_entry in cached_result.key_terms:
                    st.markdown(f"- **{term_entry['term']}**: {term_entry['meaning']}")
            st.caption(LANG_MANAGER.get_text("ai_disclaimer", lang))
        else:
            st.warning(cached_result.fallback_reason)


def render_summary_section(lang: str) -> None:
    """Section 6: Factual Incident Handoff Summary."""
    st.header(LANG_MANAGER.get_text("nav_summary", lang))
    st.write(
        "Record factual non-personal incident notes to create a copyable handoff summary "
        "for emergency responders. Avoid entering unnecessary personal identifiers."
    )

    details = st.session_state["incident_details"]
    details["approximate_time_of_incident"] = st.text_input(
        "Approximate Time of Incident (optional)",
        value=details.get("approximate_time_of_incident", ""),
        placeholder="e.g., ~10 minutes ago",
    )
    details["location_landmark"] = st.text_input(
        "General Location / Nearby Landmark (optional)",
        value=details.get("location_landmark", ""),
        placeholder="e.g., Near Main Market intersection",
    )
    details["general_observations"] = st.text_area(
        "Factual Observations (optional — no diagnosis)",
        value=details.get("general_observations", ""),
        placeholder="e.g., Bystander notes on what happened",
    )
    st.session_state["incident_details"] = details

    result = get_selected_protocol_result()
    protocol = result.protocol if (result and result.protocol) else None
    questions = (
        get_screening_questions(protocol)
        if (result and result.is_clinically_approved and protocol)
        else []
    )

    displayed_steps: list[dict[str, Any]] = []
    if result and result.is_clinically_approved and protocol:
        guidance_data = get_approved_instructions(protocol)
        viewed_ids = set(st.session_state.get("viewed_step_ids", []))
        displayed_steps = [
            s for s in guidance_data["steps"] if s["step_id"] in viewed_ids
        ]

    summary = generate_incident_summary(
        emergency_category=result.name if result else None,
        protocol_metadata=protocol,
        incident_details=details,
        screening_questions=questions,
        screening_answers=st.session_state.get(SCREENING_STATE_KEY, {}),
        evaluation_result=st.session_state.get("evaluation_result"),
        displayed_instructions=displayed_steps,
        incident_started_at=st.session_state.get("session_started_at"),
    )

    st.subheader("Copyable Handoff Summary")
    st.code(summary["plain_text"], language="text")


def render_about_section(lang: str) -> None:
    """Section 7: About & Clinical Safety Disclaimer."""
    st.header(LANG_MANAGER.get_text("nav_about", lang))
    st.markdown(
        """
### About First-Aid AI Response
**First-Aid AI Response** is a rules-first first-aid decision-support web application designed
for accessibility and reliability.

### Safety & Clinical Governance Notice
- **Not a Medical Device or Diagnostic Tool:** This software does not diagnose conditions,
  prescribe medication, or replace trained medical professionals or emergency responders.
- **Clinical Review Gate:** Emergency protocols remain inactive until clinical content is
  sourced from authoritative guidelines and signed off by a qualified professional.
- **Rules-First Safety:** Screening evaluation, red-flag detection, and emergency escalation
  are executed strictly by deterministic Python rules—never by generative AI.
- **Optional AI Scope:** When configured, Groq AI is restricted solely to simplifying the
  readability of already-approved instructions. If AI is offline or fails validation, the
  application continues in rules-only mode without interruption.
- **Connectivity Model:** Hosted web deployments require internet access for Streamlit and
  Groq AI. Local installations can run the rules engine and local JSON protocols without
  internet access, while Groq AI explanations require internet connectivity.
        """
    )


def main() -> None:
    """Configure Streamlit page and route active section."""
    st.set_page_config(
        page_title=APP_CONFIG.get("app_name", "First-Aid AI Response"),
        page_icon="🩹",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    init_session_state()

    with st.sidebar:
        available_langs = LANG_MANAGER.get_available_languages()
        lang_codes = list(available_langs.keys())
        current_lang = st.session_state.get("ui_language", "en")
        lang_idx = lang_codes.index(current_lang) if current_lang in lang_codes else 0

        selected_lang = st.selectbox(
            LANG_MANAGER.get_text("language_label", current_lang),
            options=lang_codes,
            format_func=lambda code: available_langs[code],
            index=lang_idx,
        )
        st.session_state["ui_language"] = selected_lang

        st.divider()
        nav_labels = {
            key: LANG_MANAGER.get_text(key, selected_lang) for key in SECTION_KEYS
        }
        current_section = st.session_state.get("active_section", "nav_home")
        section_idx = (
            SECTION_KEYS.index(current_section) if current_section in SECTION_KEYS else 0
        )

        chosen_section = st.radio(
            LANG_MANAGER.get_text("nav_label", selected_lang),
            options=list(SECTION_KEYS),
            format_func=lambda key: nav_labels[key],
            index=section_idx,
        )
        st.session_state["active_section"] = chosen_section

        st.divider()
        if st.button(
            LANG_MANAGER.get_text("reset_button", selected_lang),
            use_container_width=True,
        ):
            reset_session()
            st.rerun()

    # Persistent emergency banner rendered on EVERY screen
    render_emergency_banner(selected_lang)

    active = st.session_state["active_section"]
    if active == "nav_home":
        render_home_section(selected_lang)
    elif active == "nav_select":
        render_selection_section(selected_lang)
    elif active == "nav_screening":
        render_screening_section(selected_lang)
    elif active == "nav_guidance":
        render_guidance_section(selected_lang)
    elif active == "nav_ai":
        render_ai_section(selected_lang)
    elif active == "nav_summary":
        render_summary_section(selected_lang)
    elif active == "nav_about":
        render_about_section(selected_lang)


if __name__ == "__main__":
    main()
