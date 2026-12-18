"""Main Streamlit application for First-Aid AI Response."""

from __future__ import annotations

import html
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

SECTION_ICONS: dict[str, str] = {
    "nav_home": "🏠",
    "nav_select": "🚑",
    "nav_screening": "🩺",
    "nav_guidance": "📋",
    "nav_ai": "✨",
    "nav_summary": "📄",
    "nav_about": "🛡️",
}

PROTOCOL_VISUALS: dict[str, dict[str, str]] = {
    "severe_bleeding": {
        "icon": "🩸",
        "accent": "#DC2626",
        "summary": "Heavy external bleeding, wound pressure, embedded objects, and shock monitoring.",
    },
    "burns_scalds": {
        "icon": "🔥",
        "accent": "#EA580C",
        "summary": "Thermal, scald, chemical, or electrical burns—cooling, covering, and red flags.",
    },
    "choking": {
        "icon": "🫁",
        "accent": "#0284C7",
        "summary": "Airway blockage in adults, children, and infants—back blows, thrusts, and CPR escalation.",
    },
}


def inject_custom_css() -> None:
    """Inject clean, accessible healthcare-grade CSS styling."""
    st.markdown(
        """
        <style>
        /* Layout polish */
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 1120px;
        }

        /* Emergency Quick-Dial Top Bar */
        .emergency-bar {
            background: linear-gradient(90deg, #991B1B 0%, #B91C1C 100%);
            color: #FFFFFF;
            border-radius: 14px;
            padding: 0.9rem 1.2rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 4px 14px rgba(185, 28, 28, 0.18);
        }
        .emergency-bar-header {
            font-size: 0.82rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            color: #FEE2E2;
            margin-bottom: 0.55rem;
        }
        .emergency-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 0.65rem;
        }
        .emergency-pill {
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.28);
            border-radius: 10px;
            padding: 0.45rem 0.85rem;
            color: #FFFFFF !important;
            text-decoration: none !important;
            display: inline-flex;
            align-items: center;
            gap: 0.55rem;
            transition: background 0.15s ease;
        }
        .emergency-pill:hover {
            background: rgba(255, 255, 255, 0.24);
        }
        .emergency-number {
            background: #FFFFFF;
            color: #991B1B;
            font-weight: 800;
            font-size: 0.95rem;
            padding: 0.15rem 0.5rem;
            border-radius: 6px;
        }
        .emergency-name {
            font-weight: 600;
            font-size: 0.92rem;
        }
        .emergency-bar-note {
            margin-top: 0.5rem;
            font-size: 0.78rem;
            color: #FECACA;
        }

        /* Hero Banner */
        .hero-card {
            background: linear-gradient(135deg, #0F172A 0%, #0F766E 100%);
            color: #FFFFFF;
            border-radius: 16px;
            padding: 1.8rem 2rem;
            margin-bottom: 1.4rem;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
        }
        .hero-badge {
            display: inline-block;
            background: rgba(255, 255, 255, 0.16);
            color: #CCFBF1;
            font-size: 0.75rem;
            font-weight: 700;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            padding: 0.25rem 0.7rem;
            border-radius: 999px;
            margin-bottom: 0.65rem;
        }
        .hero-title {
            font-size: 2rem;
            font-weight: 800;
            margin: 0 0 0.35rem 0;
            line-height: 1.2;
        }
        .hero-subtitle {
            font-size: 1.02rem;
            color: #E2E8F0;
            margin: 0;
            max-width: 720px;
        }

        /* Workflow Stepper */
        .stepper {
            display: flex;
            flex-wrap: wrap;
            gap: 0.4rem;
            margin-bottom: 1.25rem;
            padding: 0.6rem 0.85rem;
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
        }
        .stepper-item {
            font-size: 0.82rem;
            font-weight: 600;
            color: #64748B;
            padding: 0.25rem 0.65rem;
            border-radius: 999px;
        }
        .stepper-active {
            background: #0F766E;
            color: #FFFFFF;
        }
        .stepper-done {
            background: #ECFDF5;
            color: #065F46;
        }

        /* Emergency Scenario Cards */
        .scenario-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 1.15rem 1.2rem;
            min-height: 170px;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
            margin-bottom: 0.5rem;
        }
        .scenario-icon {
            font-size: 1.9rem;
            line-height: 1;
            margin-bottom: 0.5rem;
        }
        .scenario-title {
            font-size: 1.12rem;
            font-weight: 700;
            color: #0F172A;
            margin-bottom: 0.3rem;
        }
        .scenario-desc {
            font-size: 0.88rem;
            color: #475569;
            line-height: 1.45;
            margin-bottom: 0.6rem;
        }

        /* Status Pills */
        .pill-approved {
            display: inline-block;
            background: #DCFCE7;
            color: #166534;
            font-size: 0.74rem;
            font-weight: 700;
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
        }
        .pill-pending {
            display: inline-block;
            background: #FEF3C7;
            color: #92400E;
            font-size: 0.74rem;
            font-weight: 700;
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
        }
        .pill-error {
            display: inline-block;
            background: #FEE2E2;
            color: #991B1B;
            font-size: 0.74rem;
            font-weight: 700;
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
        }

        /* Guidance Step Card */
        .step-card {
            background: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-left: 6px solid #0F766E;
            border-radius: 14px;
            padding: 1.4rem 1.6rem;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
            margin: 0.85rem 0 1rem 0;
        }
        .step-badge {
            display: inline-block;
            background: #CCFBF1;
            color: #115E59;
            font-size: 0.76rem;
            font-weight: 800;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            margin-bottom: 0.55rem;
        }
        .step-title {
            font-size: 1.35rem;
            font-weight: 800;
            color: #0F172A;
            margin: 0 0 0.6rem 0;
        }
        .step-body {
            font-size: 1.06rem;
            line-height: 1.65;
            color: #1E293B;
            margin: 0;
        }
        .caution-box {
            background: #FFFBEB;
            border: 1px solid #FCD34D;
            border-left: 5px solid #D97706;
            border-radius: 10px;
            padding: 0.85rem 1.05rem;
            margin-top: 1rem;
            color: #78350F;
            font-size: 0.94rem;
            line-height: 1.5;
        }

        /* Escalation Card */
        .escalation-card {
            background: #FEF2F2;
            border: 1px solid #FCA5A5;
            border-left: 6px solid #DC2626;
            border-radius: 14px;
            padding: 1.1rem 1.35rem;
            margin-bottom: 1.15rem;
        }
        .escalation-title {
            color: #991B1B;
            font-size: 1.05rem;
            font-weight: 800;
            margin-bottom: 0.45rem;
        }
        .escalation-flags {
            color: #7F1D1D;
            font-size: 0.9rem;
            margin-bottom: 0.55rem;
        }
        .escalation-msg {
            color: #450A0A;
            font-size: 0.94rem;
            margin-bottom: 0.4rem;
            line-height: 1.5;
        }

        /* AI Readability Card */
        .ai-card {
            background: #F5F3FF;
            border: 1px solid #DDD6FE;
            border-left: 6px solid #6D28D9;
            border-radius: 14px;
            padding: 1.25rem 1.45rem;
            margin-top: 1rem;
        }
        .ai-badge {
            display: inline-block;
            background: #EDE9FE;
            color: #5B21B6;
            font-size: 0.74rem;
            font-weight: 800;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            margin-bottom: 0.55rem;
        }
        .ai-body {
            color: #1E1B4B;
            font-size: 1.03rem;
            line-height: 1.65;
            margin-bottom: 0.75rem;
        }
        .ai-term {
            background: #FFFFFF;
            border: 1px solid #E9D5FF;
            border-radius: 8px;
            padding: 0.45rem 0.75rem;
            margin-bottom: 0.4rem;
            font-size: 0.92rem;
            color: #312E81;
        }

        /* Architecture Strip Cards */
        .arch-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.9rem 1rem;
            height: 100%;
        }
        .arch-num {
            font-size: 0.76rem;
            font-weight: 800;
            color: #0F766E;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }
        .arch-title {
            font-size: 0.96rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0.2rem 0;
        }
        .arch-desc {
            font-size: 0.84rem;
            color: #475569;
            line-height: 1.4;
        }

        /* Sidebar Branding */
        .sidebar-brand {
            background: #0F172A;
            color: #FFFFFF;
            border-radius: 12px;
            padding: 0.9rem 1rem;
            margin-bottom: 0.85rem;
        }
        .sidebar-brand-title {
            font-size: 1.05rem;
            font-weight: 800;
            margin: 0;
        }
        .sidebar-brand-sub {
            font-size: 0.76rem;
            color: #94A3B8;
            margin-top: 0.2rem;
        }

        /* Make buttons feel crisp and touch-friendly */
        div.stButton > button {
            border-radius: 10px;
            font-weight: 600;
            min-height: 2.75rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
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


def select_protocol_and_navigate(protocol_id: str) -> None:
    """Select an emergency protocol, clear prior protocol state, and move to screening."""
    if st.session_state.get("selected_protocol_id") != protocol_id:
        clear_screening_state(st.session_state)
        st.session_state["evaluation_result"] = None
        st.session_state["current_step_index"] = 0
        st.session_state["viewed_step_ids"] = []
        st.session_state["ai_explanations_cache"] = {}
    st.session_state["selected_protocol_id"] = protocol_id
    st.session_state["active_section"] = "nav_screening"
    st.rerun()


def get_selected_protocol_result() -> Optional[ProtocolLoadResult]:
    """Load the currently selected protocol fresh via ProtocolLoader."""
    protocol_id = st.session_state.get("selected_protocol_id")
    if not protocol_id:
        return None
    return PROTOCOL_LOADER.load_protocol_by_id(protocol_id)


def render_emergency_banner(lang: str) -> None:
    """Render a compact, high-visibility verified emergency quick-dial bar on every screen."""
    contacts_info = get_verified_enabled_contacts()
    title = html.escape(LANG_MANAGER.get_text("emergency_banner_title", lang))

    if contacts_info["has_verified_contacts"]:
        pills_html: list[str] = []
        coverage_notes: list[str] = []
        for contact in contacts_info["verified_contacts"]:
            name = html.escape(str(contact["service_name"]))
            number = html.escape(str(contact["contact_number"]))
            coverage = html.escape(str(contact["geographical_coverage"]))
            pills_html.append(
                f'<a class="emergency-pill" href="tel:{number}" title="{coverage}">'
                f'<span class="emergency-name">{name}</span>'
                f'<span class="emergency-number">{number}</span>'
                f"</a>"
            )
            coverage_notes.append(f"{name}: {coverage}")

        notes_str = " • ".join(coverage_notes)
        st.markdown(
            f"""
            <div class="emergency-bar">
                <div class="emergency-bar-header">🚨 {title} — Tap to Call Immediately in Life-Threatening Emergencies</div>
                <div class="emergency-pills">{''.join(pills_html)}</div>
                <div class="emergency-bar-note">Regional coverage varies: {notes_str}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        notice = html.escape(LANG_MANAGER.get_text("emergency_banner_unverified", lang))
        st.warning(f"🚨 **{title}:** {notice}")


def render_workflow_stepper(active_section: str, lang: str) -> None:
    """Render a visual progress strip for the 5 core emergency workflow steps."""
    workflow_steps = [
        ("nav_select", LANG_MANAGER.get_text("nav_select", lang)),
        ("nav_screening", LANG_MANAGER.get_text("nav_screening", lang)),
        ("nav_guidance", LANG_MANAGER.get_text("nav_guidance", lang)),
        ("nav_ai", LANG_MANAGER.get_text("nav_ai", lang)),
        ("nav_summary", LANG_MANAGER.get_text("nav_summary", lang)),
    ]
    if active_section not in [s[0] for s in workflow_steps]:
        return

    active_idx = [s[0] for s in workflow_steps].index(active_section)
    items_html: list[str] = []
    for idx, (_, label) in enumerate(workflow_steps):
        safe_label = html.escape(label)
        if idx < active_idx:
            cls = "stepper-item stepper-done"
            prefix = "✓ "
        elif idx == active_idx:
            cls = "stepper-item stepper-active"
            prefix = f"{idx + 1}. "
        else:
            cls = "stepper-item"
            prefix = f"{idx + 1}. "
        items_html.append(f'<span class="{cls}">{prefix}{safe_label}</span>')

    st.markdown(f'<div class="stepper">{"".join(items_html)}</div>', unsafe_allow_html=True)


def render_escalation_alert(
    protocol: dict[str, Any],
    evaluation_result: Optional[dict[str, Any]],
    compact: bool = False,
) -> None:
    """Display structured high-priority warnings whenever rules require escalation."""
    if not evaluation_result or not evaluation_result.get("escalation_required"):
        return

    package = build_escalation_package(protocol, evaluation_result)
    flags_text = html.escape(
        ", ".join(r["label"] for r in package["matched_red_flags"])
    )

    if compact:
        with st.expander(
            f"🚨 URGENT ESCALATION ACTIVE — {len(package['matched_red_flags'])} Warning Sign(s) Detected (Click for details)",
            expanded=False,
        ):
            st.markdown(f"**Detected Warning Sign(s):** {flags_text}")
            for msg in package["messages"]:
                st.error(f"**{msg['title']}:** {msg['message']}")
        return

    msgs_html = "".join(
        f'<div class="escalation-msg"><strong>{html.escape(m["title"])}:</strong> {html.escape(m["message"])}</div>'
        for m in package["messages"]
    )
    st.markdown(
        f"""
        <div class="escalation-card">
            <div class="escalation-title">🚨 URGENT EMERGENCY ESCALATION REQUIRED</div>
            <div class="escalation-flags"><strong>Warning Sign(s) Detected:</strong> {flags_text}</div>
            {msgs_html}
        </div>
        """,
        unsafe_allow_html=True,
    )
    if not package["contacts_available"]:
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


def render_protocol_cards(protocols: list[ProtocolLoadResult], key_prefix: str) -> None:
    """Render clean 3-column interactive cards for selecting an emergency."""
    cols = st.columns(min(3, max(1, len(protocols))))
    for idx, proto_res in enumerate(protocols):
        visual = PROTOCOL_VISUALS.get(
            proto_res.protocol_id,
            {
                "icon": "🩹",
                "accent": "#0F766E",
                "summary": "Structured rules-first emergency screening and step-by-step guidance.",
            },
        )
        if proto_res.is_clinically_approved:
            badge_html = '<span class="pill-approved">✓ Clinically Approved</span>'
        elif proto_res.status_code == "unreviewed":
            badge_html = '<span class="pill-pending">⏳ Pending Review</span>'
        else:
            badge_html = f'<span class="pill-error">Unavailable ({html.escape(proto_res.status_code)})</span>'

        is_selected = st.session_state.get("selected_protocol_id") == proto_res.protocol_id
        border_style = (
            f"border: 2px solid {visual['accent']};" if is_selected else ""
        )

        with cols[idx % len(cols)]:
            st.markdown(
                f"""
                <div class="scenario-card" style="{border_style}">
                    <div class="scenario-icon">{visual['icon']}</div>
                    <div class="scenario-title">{html.escape(proto_res.name)}</div>
                    <div class="scenario-desc">{html.escape(visual['summary'])}</div>
                    {badge_html}
                </div>
                """,
                unsafe_allow_html=True,
            )
            btn_label = f"Selected: {proto_res.name}" if is_selected else f"Start {proto_res.name}"
            if st.button(
                btn_label,
                key=f"{key_prefix}_{proto_res.protocol_id}",
                type="primary" if is_selected or proto_res.is_clinically_approved else "secondary",
                width="stretch",
            ):
                select_protocol_and_navigate(proto_res.protocol_id)


def render_home_section(lang: str) -> None:
    """Section 1: Home / Emergency Dashboard."""
    title = html.escape(LANG_MANAGER.get_text("app_title", lang))
    subtitle = html.escape(LANG_MANAGER.get_text("app_subtitle", lang))

    st.markdown(
        f"""
        <div class="hero-card">
            <div class="hero-badge">Rules-First Hybrid Safety System</div>
            <div class="hero-title">🩹 {title}</div>
            <p class="hero-subtitle">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    protocols = PROTOCOL_LOADER.list_available_protocols()
    st.subheader("Quick Start — Select an Emergency")
    if protocols:
        render_protocol_cards(protocols, key_prefix="home_select")
    else:
        st.error("No protocol files found in `data/protocols/`.")

    st.divider()

    # Compact System Readiness Metrics
    approved_count = sum(1 for p in protocols if p.is_clinically_approved)
    contacts_info = get_verified_enabled_contacts()
    ai_explainer = AIExplainer(app_config=APP_CONFIG)
    ai_status = "Ready (Groq)" if ai_explainer.is_configured() else "Rules-Only Mode"

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Emergency Protocols", len(protocols))
    m2.metric("Active & Approved", approved_count)
    m3.metric("Verified Contacts", len(contacts_info["verified_contacts"]))
    m4.metric("Optional AI Helper", ai_status)

    st.markdown("#### How Safety Works Here")
    a1, a2, a3, a4 = st.columns(4)
    arch_items = [
        ("Step 1", "Verified Protocols", "Structured JSON checklists grounded in authoritative first-aid guidelines."),
        ("Step 2", "Deterministic Rules", "Python safety rules detect red flags and trigger urgent escalation—never AI."),
        ("Step 3", "Authoritative Steps", "Clear, step-by-step instructions remain untouched and visible at all times."),
        ("Step 4", "Optional AI Clarity", "Groq AI optionally simplifies wording only; if offline, rules mode continues."),
    ]
    for col, (num, head, desc) in zip((a1, a2, a3, a4), arch_items):
        col.markdown(
            f"""
            <div class="arch-card">
                <div class="arch-num">{num}</div>
                <div class="arch-title">{head}</div>
                <div class="arch-desc">{desc}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_selection_section(lang: str) -> None:
    """Section 2: Emergency Selection."""
    st.header(f"🚑 {LANG_MANAGER.get_text('nav_select', lang)}")
    st.caption("Choose an emergency category below to begin safety screening and step-by-step guidance.")

    protocols = PROTOCOL_LOADER.list_available_protocols()
    if not protocols:
        st.error("No protocol files were found in `data/protocols/`.")
        return

    render_protocol_cards(protocols, key_prefix="page_select")


def render_screening_section(lang: str) -> None:
    """Section 3: Quick Safety Screening."""
    st.header(f"🩺 {LANG_MANAGER.get_text('nav_screening', lang)}")
    result = get_selected_protocol_result()

    if result is None:
        st.info("Select an emergency category first to begin safety screening.")
        if st.button(LANG_MANAGER.get_text("start_cta", lang), type="primary"):
            st.session_state["active_section"] = "nav_select"
            st.rerun()
        return

    if not result.is_clinically_approved or result.protocol is None:
        render_unreviewed_protocol_notice(result, lang)
        return

    protocol = result.protocol
    visual = PROTOCOL_VISUALS.get(result.protocol_id, {"icon": "🩹"})
    st.markdown(f"### {visual['icon']} {result.name} — Quick Red-Flag Check")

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
        st.info("No screening questions are configured for this protocol.")
        return

    raw_answers: dict[str, Any] = dict(st.session_state.get(SCREENING_STATE_KEY, {}))

    for idx, question in enumerate(questions, start=1):
        qid = question["question_id"]
        current_val = raw_answers.get(qid)
        widget_key = f"screening_{protocol['protocol_id']}_{qid}"

        with st.container(border=True):
            st.markdown(f"**Question {idx} of {len(questions)}:** {question['text']}")
            if question.get("help_text"):
                st.caption(question["help_text"])

            if question["type"] == "yes_no":
                options = ["Not answered", "Yes", "No"]
                default_idx = 1 if current_val == "yes" else (2 if current_val == "no" else 0)
                choice = st.radio(
                    "Select answer",
                    options=options,
                    index=default_idx,
                    horizontal=True,
                    label_visibility="collapsed",
                    key=widget_key,
                )
                raw_answers[qid] = None if choice == "Not answered" else choice.lower()
            else:
                options = ["Not answered"] + [opt.title() for opt in question["options"]]
                default_idx = 0
                if isinstance(current_val, str):
                    for opt_idx, opt in enumerate(options[1:], start=1):
                        if opt.lower() == current_val.lower():
                            default_idx = opt_idx
                            break
                choice = st.selectbox(
                    "Select option",
                    options=options,
                    index=default_idx,
                    label_visibility="collapsed",
                    key=widget_key,
                )
                raw_answers[qid] = None if choice == "Not answered" else choice.lower()

    st.session_state[SCREENING_STATE_KEY] = raw_answers

    c1, c2 = st.columns([2, 2])
    if c1.button(
        LANG_MANAGER.get_text("evaluate_btn", lang),
        type="primary",
        width="stretch",
    ):
        structured = collect_structured_responses(questions, raw_answers)
        evaluation = evaluate_screening(protocol, structured["answers"])
        st.session_state["evaluation_result"] = evaluation

    if c2.button(
        LANG_MANAGER.get_text("continue_guidance_btn", lang),
        width="stretch",
    ):
        if st.session_state.get("evaluation_result") is None:
            structured = collect_structured_responses(questions, raw_answers)
            st.session_state["evaluation_result"] = evaluate_screening(
                protocol, structured["answers"]
            )
        st.session_state["active_section"] = "nav_guidance"
        st.rerun()

    evaluation = st.session_state.get("evaluation_result")
    if evaluation:
        st.divider()
        if evaluation["red_flag_detected"]:
            render_escalation_alert(protocol, evaluation, compact=False)
        else:
            st.success("✓ No configured warning signs were triggered by your current answers.")
            st.caption(LANG_MANAGER.get_text("non_clearance_notice", lang))


def render_guidance_section(lang: str) -> None:
    """Section 4: Approved Step-by-Step First-Aid Guidance."""
    st.header(f"📋 {LANG_MANAGER.get_text('nav_guidance', lang)}")
    result = get_selected_protocol_result()

    if result is None:
        st.info("Select an emergency category first to view approved instructions.")
        if st.button(LANG_MANAGER.get_text("start_cta", lang), type="primary"):
            st.session_state["active_section"] = "nav_select"
            st.rerun()
        return

    if not result.is_clinically_approved or result.protocol is None:
        render_unreviewed_protocol_notice(result, lang)
        return

    protocol = result.protocol
    render_escalation_alert(
        protocol, st.session_state.get("evaluation_result"), compact=True
    )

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

    visual = PROTOCOL_VISUALS.get(result.protocol_id, {"icon": "🩹"})
    st.markdown(f"### {visual['icon']} {result.name}")
    st.progress(
        (current_idx + 1) / total_steps,
        text=f"Step {current_idx + 1} of {total_steps}",
    )

    caution_html = ""
    if active_step.get("caution"):
        caution_html = (
            f'<div class="caution-box"><strong>⚠️ Safety Caution:</strong> '
            f'{html.escape(active_step["caution"])}</div>'
        )

    st.markdown(
        f"""
        <div class="step-card">
            <div class="step-badge">Authoritative Approved Step {active_step['step_number']} of {total_steps}</div>
            <div class="step-title">{html.escape(active_step['title'])}</div>
            <p class="step-body">{html.escape(active_step['instruction'])}</p>
            {caution_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

    nav_cols = st.columns([1, 1, 1.5])
    if nav_cols[0].button(
        LANG_MANAGER.get_text("prev_step", lang),
        disabled=(current_idx == 0),
        width="stretch",
    ):
        st.session_state["current_step_index"] = clamp_step_index(current_idx - 1, total_steps)
        st.rerun()

    if nav_cols[1].button(
        LANG_MANAGER.get_text("next_step", lang),
        disabled=(current_idx >= total_steps - 1),
        type="primary",
        width="stretch",
    ):
        st.session_state["current_step_index"] = clamp_step_index(current_idx + 1, total_steps)
        st.rerun()

    if nav_cols[2].button(
        f"✨ {LANG_MANAGER.get_text('ask_ai_btn', lang)}",
        width="stretch",
    ):
        st.session_state["active_section"] = "nav_ai"
        st.rerun()

    if current_idx == total_steps - 1:
        st.markdown("")
        if st.button(
            LANG_MANAGER.get_text("go_summary_btn", lang),
            type="primary",
            width="stretch",
        ):
            st.session_state["active_section"] = "nav_summary"
            st.rerun()

    with st.expander("View All Approved Steps & Clinical Sources"):
        for step in steps:
            st.markdown(f"**Step {step['step_number']} — {step['title']}**")
            st.write(step["instruction"])
            if step.get("caution"):
                st.caption(f"⚠️ Caution: {step['caution']}")
        sources = protocol.get("sources", [])
        if sources:
            st.divider()
            st.markdown("**Clinical Guideline Sources:**")
            for src in sources:
                if isinstance(src, dict):
                    st.caption(
                        f"• {src.get('organization', 'Reference')} — {src.get('title', '')}"
                    )


def render_ai_section(lang: str) -> None:
    """Section 5: Optional Groq AI Plain-Language Explanation."""
    st.header(f"✨ {LANG_MANAGER.get_text('nav_ai', lang)}")
    result = get_selected_protocol_result()

    if result is None:
        st.info("Select an emergency category first to use optional AI explanations.")
        return

    if not result.is_clinically_approved or result.protocol is None:
        render_unreviewed_protocol_notice(result, lang)
        return

    protocol = result.protocol
    render_escalation_alert(
        protocol, st.session_state.get("evaluation_result"), compact=True
    )

    guidance_data = get_approved_instructions(protocol)
    if not guidance_data["is_available"]:
        st.warning(guidance_data["notice"])
        return

    steps = guidance_data["steps"]
    step_labels = [f"Step {s['step_number']}: {s['title']}" for s in steps]
    default_idx = clamp_step_index(st.session_state.get("current_step_index", 0), len(steps))
    selected_label = st.selectbox(
        "Choose an approved step to simplify:",
        step_labels,
        index=default_idx,
    )
    selected_step = steps[step_labels.index(selected_label)]

    # Always keep the original approved instruction visible and authoritative.
    st.markdown(
        f"""
        <div class="step-card">
            <div class="step-badge">Original Approved Instruction (Authoritative)</div>
            <div class="step-title">Step {selected_step['step_number']}: {html.escape(selected_step['title'])}</div>
            <p class="step-body">{html.escape(selected_step['instruction'])}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cache_key = f"{protocol['protocol_id']}:{selected_step['step_id']}:{lang}"
    if st.button(
        f"✨ {LANG_MANAGER.get_text('generate_ai_btn', lang)}",
        type="primary",
        width="stretch",
    ):
        explainer = AIExplainer(app_config=APP_CONFIG)
        with st.spinner("Generating plain-language explanation via Groq AI..."):
            ai_result = explainer.explain_instruction(
                approved_instruction=selected_step["instruction"],
                step_title=selected_step["title"],
                target_language=lang,
            )
        st.session_state["ai_explanations_cache"][cache_key] = ai_result

    cached_result = st.session_state["ai_explanations_cache"].get(cache_key)
    if cached_result is not None:
        if cached_result.success:
            terms_html = ""
            if cached_result.key_terms:
                term_rows = "".join(
                    f'<div class="ai-term"><strong>{html.escape(t["term"])}:</strong> '
                    f'{html.escape(t["meaning"])}</div>'
                    for t in cached_result.key_terms
                )
                terms_html = f'<div style="margin-top:0.75rem;"><strong>Key Terms Clarified</strong>{term_rows}</div>'

            direction = "rtl" if lang == "ur" else "ltr"
            st.markdown(
                f"""
                <div class="ai-card" dir="{direction}">
                    <div class="ai-badge">✨ Simplified AI Readability Aid — Not a Replacement for Approved Guidance</div>
                    <div class="ai-body">{html.escape(cached_result.simplified_explanation or '')}</div>
                    {terms_html}
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.caption(
                f"{LANG_MANAGER.get_text('ai_disclaimer', lang)} "
                f"(Model: `{cached_result.model_used}`)"
            )
        else:
            st.warning(f"⚠️ {cached_result.fallback_reason}")


def render_summary_section(lang: str) -> None:
    """Section 6: Factual Incident Handoff Summary."""
    st.header(f"📄 {LANG_MANAGER.get_text('nav_summary', lang)}")
    st.caption(
        "Record brief factual bystander notes to share with Rescue / ambulance responders. "
        "Avoid entering unnecessary personal identifiers."
    )

    left_col, right_col = st.columns([1, 1.35], gap="large")

    with left_col:
        st.subheader("Optional Bystander Notes")
        details = st.session_state["incident_details"]
        details["approximate_time_of_incident"] = st.text_input(
            "Approximate Time of Incident",
            value=details.get("approximate_time_of_incident", ""),
            placeholder="e.g., ~10 minutes ago",
        )
        details["location_landmark"] = st.text_input(
            "Location / Nearby Landmark",
            value=details.get("location_landmark", ""),
            placeholder="e.g., Near Main Market intersection",
        )
        details["general_observations"] = st.text_area(
            "Factual Observations (no diagnosis)",
            value=details.get("general_observations", ""),
            placeholder="e.g., What happened and what first aid has been given so far",
            height=130,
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

    with right_col:
        st.subheader("Responder Handoff Summary")
        st.code(summary["plain_text"], language="text")
        st.download_button(
            label=f"⬇️ {LANG_MANAGER.get_text('download_summary_btn', lang)}",
            data=summary["plain_text"],
            file_name="first_aid_incident_summary.txt",
            mime="text/plain",
            width="stretch",
        )


def render_about_section(lang: str) -> None:
    """Section 7: About & Clinical Safety Disclaimer."""
    st.header(f"🛡️ {LANG_MANAGER.get_text('nav_about', lang)}")

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.subheader("Rules-First Safety Design")
            st.markdown(
                """
                - **Not a Medical Device:** Does not diagnose conditions, prescribe medication,
                  or replace trained emergency medical responders.
                - **Deterministic Safety Engine:** All screening evaluations, red flags, and
                  escalation alerts are executed strictly by Python rules.
                - **Clinical Governance:** Protocols cite authoritative guidelines and require
                  local qualified clinician review before public rollout.
                """
            )
    with c2:
        with st.container(border=True):
            st.subheader("AI Scope & Connectivity")
            st.markdown(
                """
                - **Strict AI Isolation:** Optional Groq AI explains only a single approved step
                  in simpler language. No personal notes or screening answers are sent to Groq.
                - **Graceful Fallback:** Any AI timeout, error, or validation failure smoothly
                  falls back to Rules-Only Mode.
                - **Connectivity:** Hosted web app requires internet; local installation runs
                  rules and JSON protocols without internet (Groq AI requires internet).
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
    inject_custom_css()

    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-brand">
                <div class="sidebar-brand-title">🩹 First-Aid AI Response</div>
                <div class="sidebar-brand-sub">Rules-First Emergency Support</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        active_proto = get_selected_protocol_result()
        if active_proto is not None:
            st.success(f"Active: **{active_proto.name}**")
        else:
            st.caption("No emergency selected yet.")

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
            key: f"{SECTION_ICONS[key]}  {LANG_MANAGER.get_text(key, selected_lang)}"
            for key in SECTION_KEYS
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
            f"🔄 {LANG_MANAGER.get_text('reset_button', selected_lang)}",
            width="stretch",
        ):
            reset_session()
            st.rerun()

    # Persistent verified emergency quick-dial bar rendered on EVERY screen
    render_emergency_banner(selected_lang)
    render_workflow_stepper(st.session_state["active_section"], selected_lang)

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
