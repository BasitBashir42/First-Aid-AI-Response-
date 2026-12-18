"""Language management decoupled from clinical protocol content."""

from __future__ import annotations

from typing import Any

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "ur": "اردو (Urdu — UI)",
    "ur_roman": "Roman Urdu (UI)",
}

UI_STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "app_title": "First-Aid AI Response",
        "app_subtitle": "Calm, Rules-First First-Aid Guidance & Emergency Support",
        "nav_label": "Workflow Sections",
        "nav_home": "Home Dashboard",
        "nav_select": "Select Emergency",
        "nav_screening": "Safety Screening",
        "nav_guidance": "First-Aid Steps",
        "nav_ai": "AI Plain Explanation",
        "nav_summary": "Incident Summary",
        "nav_about": "About & Safety",
        "reset_button": "Reset Active Session",
        "language_label": "Interface Language",
        "emergency_banner_title": "Emergency Services",
        "emergency_banner_unverified": (
            "No verified local emergency contact numbers are currently enabled. "
            "If someone is in immediate danger, contact local emergency services or go to the nearest hospital."
        ),
        "protocol_unavailable_title": "Protocol Not Yet Clinically Approved",
        "protocol_unavailable_body": (
            "This emergency protocol is currently a technical template awaiting clinical review "
            "against authoritative first-aid guidelines. To protect user safety, unreviewed "
            "screening questions, red-flag criteria, and treatment steps cannot be displayed."
        ),
        "clinical_language_notice": (
            "Clinical instructions are displayed in their verified source language ({protocol_lang}) "
            "because a verified clinical translation for {ui_lang} is not yet available."
        ),
        "ai_disclaimer": (
            "Simplified AI explanation for readability only. It does not replace the original "
            "approved instruction or emergency medical services."
        ),
        "non_clearance_notice": (
            "Important: Absence of a configured warning sign does not confirm the situation is "
            "medically safe. Always seek qualified medical care when uncertain."
        ),
        "start_cta": "Select an Emergency",
        "evaluate_btn": "Evaluate Safety Screening",
        "continue_guidance_btn": "Continue to First-Aid Steps →",
        "prev_step": "← Previous Step",
        "next_step": "Next Step →",
        "ask_ai_btn": "Explain This Step Simply (AI)",
        "generate_ai_btn": "Generate Plain-Language Explanation",
        "go_summary_btn": "Create Incident Handoff Summary →",
        "download_summary_btn": "Download Handoff Summary (.txt)",
    },
    "ur": {
        "app_title": "فرسٹ ایڈ اے آئی رسپانس",
        "app_subtitle": "اصولوں پر مبنی فوری ابتدائی طبی امداد اور ہنگامی رہنمائی",
        "nav_label": "مینو",
        "nav_home": "ہوم ڈیش بورڈ",
        "nav_select": "ایمرجنسی کا انتخاب",
        "nav_screening": "فوری حفاظتی اسکریننگ",
        "nav_guidance": "ابتدائی طبی امداد کے مراحل",
        "nav_ai": "آسان اے آئی وضاحت",
        "nav_summary": "واقعے کا خلاصہ",
        "nav_about": "تعارف اور حفاظت",
        "reset_button": "سیشن ری سیٹ کریں",
        "language_label": "انٹرفیس کی زبان",
        "emergency_banner_title": "ہنگامی خدمات",
        "emergency_banner_unverified": (
            "اس وقت کوئی تصدیق شدہ ہنگامی نمبر فعال نہیں ہے۔ فوری خطرے کی صورت میں "
            "قریبی ہسپتال یا مقامی ہنگامی خدمات سے رابطہ کریں۔"
        ),
        "protocol_unavailable_title": "پروٹوکول ابھی طبی طور پر منظور شدہ نہیں ہے",
        "protocol_unavailable_body": (
            "یہ ہنگامی پروٹوکول فی الحال طبی نظرثانی کا منتظر ہے۔ حفاظت کے پیش نظر "
            "غیر تصدیق شدہ طبی ہدایات نہیں دکھائی جا سکتیں۔"
        ),
        "clinical_language_notice": (
            "طبی ہدایات اپنی تصدیق شدہ اصل زبان ({protocol_lang}) میں دکھائی جا رہی ہیں "
            "کیونکہ {ui_lang} میں تصدیق شدہ طبی ترجمہ ابھی دستیاب نہیں ہے۔"
        ),
        "ai_disclaimer": (
            "یہ صرف آسانی سے سمجھنے کے لیے اے آئی کی سادہ وضاحت ہے۔ یہ اصل منظور شدہ ہدایات یا "
            "ہنگامی خدمات کا متبادل نہیں ہے۔"
        ),
        "non_clearance_notice": (
            "اہم: خطرے کی علامت کا ظاہر نہ ہونا محفوظ ہونے کی ضمانت نہیں ہے۔ "
            "شک کی صورت میں فوری طبی ماہر سے رجوع کریں۔"
        ),
        "start_cta": "ایمرجنسی منتخب کریں",
        "evaluate_btn": "اسکریننگ کا جائزہ لیں",
        "continue_guidance_btn": "ابتدائی طبی امداد کے مراحل دیکھیں ←",
        "prev_step": "پچھلا مرحلہ",
        "next_step": "اگلا مرحلہ",
        "ask_ai_btn": "اس مرحلے کی آسان وضاحت (AI)",
        "generate_ai_btn": "آسان زبان میں وضاحت حاصل کریں",
        "go_summary_btn": "واقعے کا خلاصہ بنائیں",
        "download_summary_btn": "خلاصہ ڈاؤن لوڈ کریں (.txt)",
    },
    "ur_roman": {
        "app_title": "First-Aid AI Response",
        "app_subtitle": "Aasaan, Rules-First Ibtidai Tibbi Imdad aur Emergency Rahnumai",
        "nav_label": "Menu",
        "nav_home": "Home Dashboard",
        "nav_select": "Emergency Chunein",
        "nav_screening": "Hifazati Screening",
        "nav_guidance": "First-Aid Marahil",
        "nav_ai": "Aasaan AI Wazahat",
        "nav_summary": "Waqia ka Khulasa",
        "nav_about": "Taaruf aur Hifazat",
        "reset_button": "Session Reset Karein",
        "language_label": "Interface Zaban",
        "emergency_banner_title": "Emergency Khidmat",
        "emergency_banner_unverified": (
            "Is waqt koi tasdeeq shuda emergency number active nahi hai. "
            "Fauri khatre ki surat mein qareebi hospital ya emergency services se rabta karein."
        ),
        "protocol_unavailable_title": "Protocol Abhi Clinically Approved Nahi Hai",
        "protocol_unavailable_body": (
            "Yeh protocol abhi clinical review ka muntazir hai. Hifazat ke liye "
            "ghair-tasdeeq shuda tibbi hidayat nahi dikhayi ja saktin."
        ),
        "clinical_language_notice": (
            "Tibbi hidayat apni tasdeeq shuda asal zaban ({protocol_lang}) mein dikhayi ja rahi hain "
            "kyunke {ui_lang} mein verified clinical tarjuma abhi dastiyab nahi hai."
        ),
        "ai_disclaimer": (
            "Yeh sirf samajhne ki asani ke liye AI ki sada wazahat hai. Yeh asal manzoor shuda "
            "hidayat ya emergency services ka mutabadil nahi hai."
        ),
        "non_clearance_notice": (
            "Ahem: Kisi red flag ka zahir na hona mehfooz hone ki zamanat nahi hai. "
            "Shak ki surat mein fauri doctor ya hospital se ruju karein."
        ),
        "start_cta": "Emergency Chunein",
        "evaluate_btn": "Screening Check Karein",
        "continue_guidance_btn": "First-Aid Steps Dekhein →",
        "prev_step": "← Pichla Step",
        "next_step": "Agla Step →",
        "ask_ai_btn": "Is Step Ki Aasaan Wazahat (AI)",
        "generate_ai_btn": "Aasaan Wazahat Banayein (AI)",
        "go_summary_btn": "Incident Summary Banayein →",
        "download_summary_btn": "Summary Download Karein (.txt)",
    },
}


class LanguageManager:
    """Manages UI localization while protecting verified clinical protocol language."""

    def __init__(self, default_language: str = "en") -> None:
        self.default_language = (
            default_language if default_language in SUPPORTED_LANGUAGES else "en"
        )

    def get_available_languages(self) -> dict[str, str]:
        """Return mapping of language code to human-readable label."""
        return dict(SUPPORTED_LANGUAGES)

    def get_text(self, key: str, language: str | None = None, **kwargs: Any) -> str:
        """Retrieve a localized UI string with English fallback."""
        lang = language if language in UI_STRINGS else self.default_language
        template = UI_STRINGS.get(lang, {}).get(key) or UI_STRINGS["en"].get(key, key)
        if kwargs:
            try:
                return template.format(**kwargs)
            except KeyError:
                return template
        return template

    def is_clinical_translation_available(
        self, protocol: dict[str, Any], target_language: str
    ) -> bool:
        """Return True only when verified clinical content exists for target_language."""
        if not isinstance(protocol, dict):
            return False

        if protocol.get("language") == target_language:
            return True

        translations = protocol.get("verified_translations")
        if isinstance(translations, dict):
            entry = translations.get(target_language)
            if isinstance(entry, dict) and entry.get("verified") is True:
                return True

        return False
