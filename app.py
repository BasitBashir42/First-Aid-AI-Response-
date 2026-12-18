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
from src.pdf_generator import generate_incident_pdf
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
        "summary": "Heavy external bleeding, firm pressure, embedded objects, and shock monitoring.",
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

SHORT_COVERAGE_TAGS: dict[str, str] = {
    "pk_rescue_1122": "Punjab, Sindh & participating districts",
    "pk_edhi_115": "Major cities across Pakistan",
    "pk_chhipa_1020": "Karachi & selected Sindh regions",
}


def inject_custom_css() -> None:
    """Inject modern, accessible healthcare-grade CSS styling."""
    st.markdown(
        """
        <style>
        /* Ensure Streamlit Cloud top toolbar NEVER clips the emergency bar */
        .block-container {
            padding-top: 3.4rem !important;
            padding-bottom: 3rem !important;
            max-width: 1160px;
        }

        /* Sidebar Modernization */
        section[data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E2E8F0;
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.25rem !important;
        }
        section[data-testid="stSidebar"] div.stButton > button {
            text-align: left;
            justify-content: flex-start;
            border-radius: 10px;
            font-weight: 600;
            padding: 0.52rem 0.85rem;
            min-height: 2.55rem;
            border: 1px solid #E2E8F0;
            transition: all 0.16s ease;
        }
        section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
            background-color: #F8FAFC;
            color: #1E293B;
        }
        section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover {
            background-color: #F1F5F9;
            border-color: #0F766E;
            color: #0F766E;
        }
        section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
            background: linear-gradient(90deg, #0F766E 0%, #0D9488 100%);
            color: #FFFFFF;
            border: 1px solid #0F766E;
            box-shadow: 0 3px 10px rgba(15, 118, 110, 0.24);
        }

        .sidebar-brand {
            background: linear-gradient(135deg, #0F172A 0%, #134E4A 100%);
            color: #FFFFFF;
            border-radius: 14px;
            padding: 1rem 1.05rem;
            margin-bottom: 0.9rem;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.14);
        }
        .sidebar-brand-title {
            font-size: 1.05rem;
            font-weight: 800;
            margin: 0;
        }
        .sidebar-brand-sub {
            font-size: 0.76rem;
            color: #99F6E4;
            margin-top: 0.2rem;
        }
        .sidebar-section-label {
            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #64748B;
            margin: 0.8rem 0 0.4rem 0.15rem;
        }
        .active-case-pill {
            background: #ECFDF5;
            border: 1px solid #A7F3D0;
            color: #065F46;
            border-radius: 10px;
            padding: 0.45rem 0.75rem;
            font-size: 0.84rem;
            font-weight: 700;
            margin-bottom: 0.65rem;
        }

        /* Emergency Quick-Dial Top Bar (Responsive Grid — Never Clips) */
        .emergency-bar {
            background: linear-gradient(100deg, #7F1D1D 0%, #B91C1C 100%);
            color: #FFFFFF;
            border-radius: 16px;
            padding: 1rem 1.25rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 6px 18px rgba(185, 28, 28, 0.20);
        }
        .emergency-bar-top {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.4rem;
            margin-bottom: 0.75rem;
        }
        .emergency-bar-title {
            font-size: 0.86rem;
            font-weight: 800;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: #FFFFFF;
            line-height: 1.35;
        }
        .emergency-bar-sub {
            font-size: 0.76rem;
            color: #FECACA;
        }
        .emergency-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(225px, 1fr));
            gap: 0.65rem;
        }
        .emergency-card-link {
            background: rgba(255, 255, 255, 0.13);
            border: 1px solid rgba(255, 255, 255, 0.28);
            border-radius: 12px;
            padding: 0.6rem 0.85rem;
            color: #FFFFFF !important;
            text-decoration: none !important;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.6rem;
            transition: transform 0.12s ease, background 0.15s ease;
        }
        .emergency-card-link:hover {
            background: rgba(255, 255, 255, 0.22);
            transform: translateY(-1px);
        }
        .emergency-card-name {
            font-weight: 700;
            font-size: 0.92rem;
            color: #FFFFFF;
            line-height: 1.25;
        }
        .emergency-card-region {
            font-size: 0.73rem;
            color: #FEE2E2;
            margin-top: 0.15rem;
            line-height: 1.25;
        }
        .emergency-dial-badge {
            background: #FFFFFF;
            color: #991B1B;
            font-weight: 900;
            font-size: 1rem;
            padding: 0.28rem 0.65rem;
            border-radius: 8px;
            white-space: nowrap;
            box-shadow: 0 2px 6px rgba(0, 0, 0, 0.14);
        }

        /* Hero Banner */
        .hero-card {
            background: linear-gradient(135deg, #0F172A 0%, #0F766E 100%);
            color: #FFFFFF;
            border-radius: 18px;
            padding: 1.75rem 2rem;
            margin-bottom: 1.4rem;
            box-shadow: 0 10px 26px rgba(15, 23, 42, 0.13);
        }
        .hero-badge {
            display: inline-block;
            background: rgba(255, 255, 255, 0.16);
            color: #CCFBF1;
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            padding: 0.24rem 0.75rem;
            border-radius: 999px;
            margin-bottom: 0.65rem;
        }
        .hero-title {
            font-size: 1.95rem;
            font-weight: 800;
            margin: 0 0 0.35rem 0;
            line-height: 1.2;
        }
        .hero-subtitle {
            font-size: 1rem;
            color: #E2E8F0;
            margin: 0;
            max-width: 720px;
        }

        /* Workflow Stepper */
        .stepper {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.45rem;
            margin-bottom: 1.25rem;
            padding: 0.65rem 0.9rem;
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
        }
        .stepper-item {
            font-size: 0.81rem;
            font-weight: 600;
            color: #64748B;
            padding: 0.28rem 0.72rem;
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

        /* Scenario Cards */
        .scenario-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 1.2rem 1.25rem;
            min-height: 175px;
            box-shadow: 0 3px 10px rgba(15, 23, 42, 0.04);
            margin-bottom: 0.55rem;
        }
        .scenario-icon {
            font-size: 2rem;
            line-height: 1;
            margin-bottom: 0.55rem;
        }
        .scenario-title {
            font-size: 1.12rem;
            font-weight: 800;
            color: #0F172A;
            margin-bottom: 0.3rem;
        }
        .scenario-desc {
            font-size: 0.88rem;
            color: #475569;
            line-height: 1.48;
            margin-bottom: 0.65rem;
        }
        .pill-approved {
            display: inline-block;
            background: #DCFCE7;
            color: #166534;
            font-size: 0.73rem;
            font-weight: 700;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
        }
        .pill-pending {
            display: inline-block;
            background: #FEF3C7;
            color: #92400E;
            font-size: 0.73rem;
            font-weight: 700;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
        }

        /* Interactive Screening Question Card */
        .q-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 5px solid #94A3B8;
            border-radius: 14px;
            padding: 1rem 1.2rem 0.85rem 1.2rem;
            margin-bottom: 0.45rem;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
        }
        .q-card-yes {
            background: #FEF2F2;
            border-color: #FCA5A5;
            border-left: 5px solid #DC2626;
        }
        .q-card-no {
            background: #F0FDF4;
            border-color: #BBF7D0;
            border-left: 5px solid #16A34A;
        }
        .q-top-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.5rem;
            margin-bottom: 0.45rem;
        }
        .q-num-badge {
            background: #F1F5F9;
            color: #0F172A;
            font-size: 0.74rem;
            font-weight: 800;
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
            letter-spacing: 0.04em;
        }
        .q-status-yes {
            background: #FEE2E2;
            color: #991B1B;
            font-size: 0.74rem;
            font-weight: 800;
            padding: 0.18rem 0.65rem;
            border-radius: 999px;
        }
        .q-status-no {
            background: #DCFCE7;
            color: #166534;
            font-size: 0.74rem;
            font-weight: 800;
            padding: 0.18rem 0.65rem;
            border-radius: 999px;
        }
        .q-status-pending {
            background: #F1F5F9;
            color: #64748B;
            font-size: 0.74rem;
            font-weight: 700;
            padding: 0.18rem 0.65rem;
            border-radius: 999px;
        }
        .q-text {
            font-size: 1.03rem;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.45;
            margin-bottom: 0.3rem;
        }
        .q-help {
            font-size: 0.85rem;
            color: #475569;
            line-height: 1.4;
        }

        /* Guidance Step Card */
        .step-card {
            background: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-left: 6px solid #0F766E;
            border-radius: 16px;
            padding: 1.4rem 1.6rem;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
            margin: 0.85rem 0 1rem 0;
        }
        .step-badge {
            display: inline-block;
            background: #CCFBF1;
            color: #115E59;
            font-size: 0.75rem;
            font-weight: 800;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            padding: 0.22rem 0.68rem;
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
            margin-bottom: 0.5rem;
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

        /* Visual Incident Handoff Report Card */
        .report-card {
            background: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-radius: 16px;
            overflow: hidden;
            box-shadow: 0 6px 20px rgba(15, 23, 42, 0.06);
            margin-bottom: 1rem;
        }
        .report-header {
            background: linear-gradient(120deg, #0F172A 0%, #1E293B 100%);
            color: #FFFFFF;
            padding: 1.15rem 1.35rem;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.5rem;
        }
        .report-header-title {
            font-size: 1.08rem;
            font-weight: 800;
            margin: 0;
        }
        .report-header-meta {
            font-size: 0.78rem;
            color: #CBD5E1;
            margin-top: 0.15rem;
        }
        .report-esc-yes {
            background: #DC2626;
            color: #FFFFFF;
            font-size: 0.76rem;
            font-weight: 800;
            padding: 0.3rem 0.75rem;
            border-radius: 999px;
            letter-spacing: 0.03em;
        }
        .report-esc-no {
            background: #0F766E;
            color: #FFFFFF;
            font-size: 0.76rem;
            font-weight: 800;
            padding: 0.3rem 0.75rem;
            border-radius: 999px;
        }
        .report-body {
            padding: 1.2rem 1.35rem;
        }
        .report-meta-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 0.65rem;
            margin-bottom: 1rem;
        }
        .report-meta-box {
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.55rem 0.75rem;
        }
        .report-meta-label {
            font-size: 0.71rem;
            font-weight: 700;
            text-transform: uppercase;
            color: #64748B;
            letter-spacing: 0.04em;
        }
        .report-meta-value {
            font-size: 0.9rem;
            font-weight: 700;
            color: #0F172A;
            margin-top: 0.15rem;
        }
        .report-subhead {
            font-size: 0.82rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #0F766E;
            border-bottom: 1px solid #E2E8F0;
            padding-bottom: 0.3rem;
            margin: 0.95rem 0 0.55rem 0;
        }
        .report-qa-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.75rem;
            padding: 0.45rem 0;
            border-bottom: 1px dashed #E2E8F0;
            font-size: 0.88rem;
            color: #1E293B;
        }
        .report-chip-red {
            display: inline-block;
            background: #FEE2E2;
            color: #991B1B;
            font-size: 0.78rem;
            font-weight: 700;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            margin: 0.18rem 0.3rem 0.18rem 0;
        }
        .report-disclaimer {
            background: #F8FAFC;
            border-top: 1px solid #E2E8F0;
            padding: 0.75rem 1.35rem;
            font-size: 0.78rem;
            color: #475569;
        }

        /* Architecture Strip Cards */
        .arch-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.95rem 1rem;
            height: 100%;
        }
        .arch-num {
            font-size: 0.74rem;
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
            line-height: 1.42;
        }

        /* Crisp Main Buttons */
        div.stButton > button, div.stDownloadButton > button {
            border-radius: 10px;
            font-weight: 600;
            min-height: 2.65rem;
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
    """Select an emergency protocol, clear prior state, and move to screening."""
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
    """Render a responsive, non-clipping verified emergency quick-dial bar on every screen."""
    contacts_info = get_verified_enabled_contacts()
    title = html.escape(LANG_MANAGER.get_text("emergency_banner_title", lang))

    if contacts_info["has_verified_contacts"]:
        cards_html: list[str] = []
        for contact in contacts_info["verified_contacts"]:
            sid = str(contact.get("service_id", ""))
            name = html.escape(str(contact["service_name"]))
            number = html.escape(str(contact["contact_number"]))
            full_cov = html.escape(str(contact["geographical_coverage"]))
            short_cov = html.escape(
                SHORT_COVERAGE_TAGS.get(sid, str(contact["geographical_coverage"])[:42])
            )
            cards_html.append(
                f'<a class="emergency-card-link" href="tel:{number}" title="{full_cov}">'
                f'<div><div class="emergency-card-name">{name}</div>'
                f'<div class="emergency-card-region">{short_cov}</div></div>'
                f'<div class="emergency-dial-badge">📞 {number}</div>'
                f"</a>"
            )

        st.markdown(
            f"""
            <div class="emergency-bar">
                <div class="emergency-bar-top">
                    <div class="emergency-bar-title">🚨 {title} — Tap a Number to Call Immediately</div>
                    <div class="emergency-bar-sub">Regional coverage varies by province &amp; district</div>
                </div>
                <div class="emergency-grid">{''.join(cards_html)}</div>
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
        else:
            badge_html = '<span class="pill-pending">⏳ Pending Review</span>'

        is_selected = st.session_state.get("selected_protocol_id") == proto_res.protocol_id
        border_style = f"border: 2px solid {visual['accent']};" if is_selected else ""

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
            btn_label = f"✓ Active: {proto_res.name}" if is_selected else f"Start {proto_res.name} →"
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
    """Section 3: Attractive Interactive Quick Safety Screening."""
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
    answered_count = sum(1 for q in questions if raw_answers.get(q["question_id"]) in ("yes", "no") or (q["type"] != "yes_no" and raw_answers.get(q["question_id"])))

    st.progress(
        answered_count / len(questions),
        text=f"Screening Progress: {answered_count} of {len(questions)} answered — Tap Yes or No on each check below",
    )

    for idx, question in enumerate(questions, start=1):
        qid = question["question_id"]
        current_val = raw_answers.get(qid)

        if current_val == "yes":
            card_cls = "q-card q-card-yes"
            status_html = '<span class="q-status-yes">⚠️ Answered: YES</span>'
        elif current_val == "no":
            card_cls = "q-card q-card-no"
            status_html = '<span class="q-status-no">✓ Answered: NO</span>'
        elif current_val:
            card_cls = "q-card"
            status_html = f'<span class="q-status-no">✓ {html.escape(str(current_val).title())}</span>'
        else:
            card_cls = "q-card"
            status_html = '<span class="q-status-pending">• Not answered</span>'

        help_html = (
            f'<div class="q-help">💡 {html.escape(question["help_text"])}</div>'
            if question.get("help_text")
            else ""
        )

        st.markdown(
            f"""
            <div class="{card_cls}">
                <div class="q-top-row">
                    <span class="q-num-badge">CHECK {idx} OF {len(questions)}</span>
                    {status_html}
                </div>
                <div class="q-text">{html.escape(question['text'])}</div>
                {help_html}
            </div>
            """,
            unsafe_allow_html=True,
        )

        if question["type"] == "yes_no":
            b1, b2, b3 = st.columns([2, 2, 1.3])
            if b1.button(
                "⚠️ Yes",
                key=f"btn_{protocol['protocol_id']}_{qid}_yes",
                type="primary" if current_val == "yes" else "secondary",
                width="stretch",
            ):
                raw_answers[qid] = "yes"
                st.session_state[SCREENING_STATE_KEY] = raw_answers
                st.session_state["evaluation_result"] = evaluate_screening(
                    protocol, collect_structured_responses(questions, raw_answers)["answers"]
                )
                st.rerun()

            if b2.button(
                "✓ No",
                key=f"btn_{protocol['protocol_id']}_{qid}_no",
                type="primary" if current_val == "no" else "secondary",
                width="stretch",
            ):
                raw_answers[qid] = "no"
                st.session_state[SCREENING_STATE_KEY] = raw_answers
                st.session_state["evaluation_result"] = evaluate_screening(
                    protocol, collect_structured_responses(questions, raw_answers)["answers"]
                )
                st.rerun()

            if b3.button(
                "Clear",
                key=f"btn_{protocol['protocol_id']}_{qid}_clear",
                disabled=(current_val is None),
                width="stretch",
            ):
                raw_answers[qid] = None
                st.session_state[SCREENING_STATE_KEY] = raw_answers
                st.session_state["evaluation_result"] = evaluate_screening(
                    protocol, collect_structured_responses(questions, raw_answers)["answers"]
                )
                st.rerun()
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
                key=f"sel_{protocol['protocol_id']}_{qid}",
            )
            raw_answers[qid] = None if choice == "Not answered" else choice.lower()
            st.session_state[SCREENING_STATE_KEY] = raw_answers

        st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    st.divider()

    c1, c2 = st.columns([2, 2])
    if c1.button(
        f"🔍 {LANG_MANAGER.get_text('evaluate_btn', lang)}",
        type="secondary",
        width="stretch",
    ):
        structured = collect_structured_responses(questions, raw_answers)
        st.session_state["evaluation_result"] = evaluate_screening(
            protocol, structured["answers"]
        )

    if c2.button(
        LANG_MANAGER.get_text("continue_guidance_btn", lang),
        type="primary",
        width="stretch",
    ):
        structured = collect_structured_responses(questions, raw_answers)
        st.session_state["evaluation_result"] = evaluate_screening(
            protocol, structured["answers"]
        )
        st.session_state["active_section"] = "nav_guidance"
        st.rerun()

    evaluation = st.session_state.get("evaluation_result")
    if evaluation:
        st.markdown("")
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


def _render_visual_handoff_card(summary: dict[str, Any]) -> None:
    """Render an attractive visual Medical Handoff Summary Card."""
    esc_badge = (
        '<span class="report-esc-yes">🚨 URGENT ESCALATION</span>'
        if summary["escalation_required"]
        else '<span class="report-esc-no">✓ No Red Flags Triggered</span>'
    )

    proto_display = (
        "No protocol selected"
        if summary["protocol_id"] == "Not loaded"
        else f"{summary['protocol_id']} (v{summary['protocol_version']})"
    )

    details = summary["incident_details"]

    # Build Screening Q&A HTML
    if summary["screening_responses"]:
        qa_rows = []
        for item in summary["screening_responses"]:
            ans = item["answer"]
            if ans.lower() == "yes":
                pill = '<span class="q-status-yes">YES</span>'
            elif ans.lower() == "no":
                pill = '<span class="q-status-no">NO</span>'
            else:
                pill = '<span class="q-status-pending">Unanswered</span>'
            qa_rows.append(
                f'<div class="report-qa-row"><span>{html.escape(item["question"])}</span>{pill}</div>'
            )
        qa_html = "".join(qa_rows)
    else:
        qa_html = '<div style="font-size:0.86rem;color:#64748B;">No screening responses recorded yet.</div>'

    # Warning signs chips
    if summary["detected_warning_signs"]:
        warnings_html = "".join(
            f'<span class="report-chip-red">⚠️ {html.escape(w)}</span>'
            for w in summary["detected_warning_signs"]
        )
    else:
        warnings_html = '<div style="font-size:0.86rem;color:#64748B;">None detected (not a clinical clearance).</div>'

    # Steps viewed list
    if summary["instructions_displayed"]:
        steps_html = "".join(
            f'<div style="font-size:0.88rem;color:#1E293B;padding:0.18rem 0;">✓ {html.escape(s)}</div>'
            for s in summary["instructions_displayed"]
        )
    else:
        steps_html = '<div style="font-size:0.86rem;color:#64748B;">No approved steps viewed yet.</div>'

    st.markdown(
        f"""
        <div class="report-card">
            <div class="report-header">
                <div>
                    <div class="report-header-title">📋 Responder Incident Handoff Report</div>
                    <div class="report-header-meta">Generated: {html.escape(summary['generated_at'])}</div>
                </div>
                {esc_badge}
            </div>
            <div class="report-body">
                <div class="report-meta-grid">
                    <div class="report-meta-box">
                        <div class="report-meta-label">Emergency Category</div>
                        <div class="report-meta-value">{html.escape(summary['emergency_category'])}</div>
                    </div>
                    <div class="report-meta-box">
                        <div class="report-meta-label">Protocol Reference</div>
                        <div class="report-meta-value">{html.escape(proto_display)}</div>
                    </div>
                    <div class="report-meta-box">
                        <div class="report-meta-label">Approx. Time</div>
                        <div class="report-meta-value">{html.escape(details['approximate_time_of_incident'])}</div>
                    </div>
                    <div class="report-meta-box">
                        <div class="report-meta-label">Location / Landmark</div>
                        <div class="report-meta-value">{html.escape(details['location_landmark'])}</div>
                    </div>
                </div>
                <div class="report-meta-box" style="margin-bottom:0.85rem;">
                    <div class="report-meta-label">Bystander Observations</div>
                    <div class="report-meta-value" style="font-weight:500;">{html.escape(details['general_observations'])}</div>
                </div>
                <div class="report-subhead">Detected Warning Signs</div>
                <div>{warnings_html}</div>
                <div class="report-subhead">Safety Screening Responses</div>
                <div>{qa_html}</div>
                <div class="report-subhead">Approved First-Aid Steps Viewed</div>
                <div>{steps_html}</div>
            </div>
            <div class="report-disclaimer">
                <strong>Disclaimer:</strong> {html.escape(summary['disclaimer'])}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_summary_section(lang: str) -> None:
    """Section 6: Visual Incident Handoff Summary + Multi-Format PDF Downloads."""
    st.header(f"📄 {LANG_MANAGER.get_text('nav_summary', lang)}")
    st.caption(
        "Add brief factual bystander notes and export a clean Responder Handoff PDF in English, Urdu, or Roman Urdu."
    )

    left_col, right_col = st.columns([1, 1.45], gap="large")

    with left_col:
        with st.container(border=True):
            st.subheader("📝 Optional Bystander Notes")
            details = st.session_state["incident_details"]
            details["approximate_time_of_incident"] = st.text_input(
                "Approximate Time of Incident",
                value=details.get("approximate_time_of_incident", ""),
                placeholder="e.g., ~10 minutes ago",
            )
            details["location_landmark"] = st.text_input(
                "Location / Nearby Landmark",
                value=details.get("location_landmark", ""),
                placeholder="e.g., Near Liberty Roundabout, Lahore",
            )
            details["general_observations"] = st.text_area(
                "Factual Observations (no diagnosis)",
                value=details.get("general_observations", ""),
                placeholder="e.g., What happened and first aid given so far",
                height=125,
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

        contacts_info = get_verified_enabled_contacts()
        verified_contacts = contacts_info.get("verified_contacts", [])

        with st.container(border=True):
            st.subheader("📑 Export Handoff PDF")
            pdf_formats = {
                "en": "🇬🇧 English PDF",
                "ur": "🇵🇰 اردو (Urdu PDF)",
                "ur_roman": "🗣️ Roman Urdu PDF",
            }
            format_keys = list(pdf_formats.keys())
            default_fmt_idx = format_keys.index(lang) if lang in format_keys else 0
            chosen_pdf_lang = st.selectbox(
                "Choose PDF Language Format",
                options=format_keys,
                format_func=lambda code: pdf_formats[code],
                index=default_fmt_idx,
            )

            pdf_bytes, pdf_err = generate_incident_pdf(
                summary=summary,
                verified_contacts=verified_contacts,
                pdf_language=chosen_pdf_lang,
            )
            if pdf_bytes:
                st.download_button(
                    label=f"⬇️ Download {pdf_formats[chosen_pdf_lang]}",
                    data=pdf_bytes,
                    file_name=f"first_aid_handoff_{chosen_pdf_lang}.pdf",
                    mime="application/pdf",
                    type="primary",
                    width="stretch",
                )
            else:
                st.warning(pdf_err or "PDF export is currently unavailable.")

            st.download_button(
                label=f"📄 {LANG_MANAGER.get_text('download_summary_btn', lang)}",
                data=summary["plain_text"],
                file_name="first_aid_incident_summary.txt",
                mime="text/plain",
                width="stretch",
            )

    with right_col:
        _render_visual_handoff_card(summary)
        with st.expander("📋 Copy Plain Text (for WhatsApp / SMS)"):
            st.code(summary["plain_text"], language="text")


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

    contacts_info = get_verified_enabled_contacts()
    if contacts_info["has_verified_contacts"]:
        with st.container(border=True):
            st.subheader("📞 Verified Emergency Contacts & Coverage Notes")
            for c in contacts_info["verified_contacts"]:
                st.markdown(
                    f"- **{c['service_name']} (`{c['contact_number']}`)** — {c['geographical_coverage']} "
                    f"*(Verified: {c['last_verification_date']})*"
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
            visual = PROTOCOL_VISUALS.get(active_proto.protocol_id, {"icon": "🩹"})
            st.markdown(
                f'<div class="active-case-pill">{visual["icon"]} Active: {html.escape(active_proto.name)}</div>',
                unsafe_allow_html=True,
            )

        # Clean 3-pill Interface Language Switcher
        current_lang = st.session_state.get("ui_language", "en")
        st.markdown(
            f'<div class="sidebar-section-label">🌐 {html.escape(LANG_MANAGER.get_text("language_label", current_lang))}</div>',
            unsafe_allow_html=True,
        )
        l1, l2, l3 = st.columns(3)
        lang_buttons = [
            (l1, "en", "EN"),
            (l2, "ur", "اردو"),
            (l3, "ur_roman", "Roman"),
        ]
        for col, code, short_lbl in lang_buttons:
            if col.button(
                short_lbl,
                key=f"lang_btn_{code}",
                type="primary" if current_lang == code else "secondary",
                width="stretch",
            ):
                st.session_state["ui_language"] = code
                st.rerun()

        selected_lang = st.session_state.get("ui_language", "en")

        # Sleek Card-Button Workflow Navigation (replaces plain radio buttons)
        st.markdown(
            f'<div class="sidebar-section-label">🧭 {html.escape(LANG_MANAGER.get_text("nav_label", selected_lang))}</div>',
            unsafe_allow_html=True,
        )
        current_section = st.session_state.get("active_section", "nav_home")
        for key in SECTION_KEYS:
            label = f"{SECTION_ICONS[key]}  {LANG_MANAGER.get_text(key, selected_lang)}"
            if st.button(
                label,
                key=f"nav_btn_{key}",
                type="primary" if current_section == key else "secondary",
                width="stretch",
            ):
                st.session_state["active_section"] = key
                st.rerun()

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
