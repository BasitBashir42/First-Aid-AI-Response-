"""Language management decoupled from clinical protocol content."""

from __future__ import annotations

from typing import Any

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "ur": "اردو (Urdu — Interface Only)",
    "ur_roman": "Roman Urdu (Planned)",
}

UI_STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "app_title": "First-Aid AI Response",
        "app_subtitle": "Rules-First First-Aid Guidance & Emergency Support System",
        "nav_label": "Navigation",
        "nav_home": "1. Home / Emergency Dashboard",
        "nav_select": "2. Emergency Selection",
        "nav_screening": "3. Quick Safety Screening",
        "nav_guidance": "4. First-Aid Guidance",
        "nav_ai": "5. Optional AI Explanation",
        "nav_summary": "6. Incident Summary",
        "nav_about": "7. About / Disclaimer",
        "reset_button": "Reset Session",
        "language_label": "Interface Language",
        "emergency_banner_title": "Emergency Services",
        "emergency_banner_unverified": (
            "No verified local emergency contact numbers are currently enabled in configuration. "
            "If someone is in immediate danger, contact your local emergency services or go to the "
            "nearest hospital immediately."
        ),
        "protocol_unavailable_title": "Protocol Not Yet Clinically Approved",
        "protocol_unavailable_body": (
            "This emergency protocol is currently a technical template awaiting clinical review "
            "against authoritative first-aid guidelines. To protect user safety, unreviewed "
            "clinical screening questions, red-flag criteria, and treatment steps cannot be displayed."
        ),
        "clinical_language_notice": (
            "Clinical instructions are displayed in their verified source language ({protocol_lang}) "
            "because a verified clinical translation for {ui_lang} is not available."
        ),
        "ai_disclaimer": (
            "Simplified AI explanation for readability only. It does not replace the original "
            "approved instruction or emergency services."
        ),
        "non_clearance_notice": (
            "Important: Absence of a configured warning sign does not confirm that the situation "
            "is medically safe. Always seek qualified medical help when uncertain."
        ),
    },
    "ur": {
        "app_title": "فرسٹ ایڈ اے آئی رسپانس",
        "app_subtitle": "اصولوں پر مبنی ابتدائی طبی امداد اور ہنگامی معاونت کا نظام",
        "nav_label": "نیویگیشن",
        "nav_home": "1. ہوم / ایمرجنسی ڈیش بورڈ",
        "nav_select": "2. ایمرجنسی کا انتخاب",
        "nav_screening": "3. فوری حفاظتی اسکریننگ",
        "nav_guidance": "4. ابتدائی طبی امداد کی رہنمائی",
        "nav_ai": "5. اختیاری اے آئی وضاحت",
        "nav_summary": "6. واقعے کا خلاصہ",
        "nav_about": "7. تعارف / دستبرداری",
        "reset_button": "سیشن ری سیٹ کریں",
        "language_label": "انٹرفیس کی زبان",
        "emergency_banner_title": "ہنگامی خدمات",
        "emergency_banner_unverified": (
            "اس وقت ترتیب میں کوئی تصدیق شدہ مقامی ہنگامی نمبر فعال نہیں ہے۔ "
            "فوری خطرے کی صورت میں اپنی مقامی ہنگامی خدمات سے رابطہ کریں یا قریبی ہسپتال جائیں۔"
        ),
        "protocol_unavailable_title": "پروٹوکول ابھی طبی طور پر منظور شدہ نہیں ہے",
        "protocol_unavailable_body": (
            "یہ ہنگامی پروٹوکول فی الحال ایک تکنیکی ٹیمپلیٹ ہے جو مستند طبی نظرثانی کا منتظر ہے۔ "
            "حفاظت کے پیش نظر غیر تصدیق شدہ طبی ہدایات نہیں دکھائی جا سکتیں۔"
        ),
        "clinical_language_notice": (
            "طبی ہدایات اپنی تصدیق شدہ اصل زبان ({protocol_lang}) میں دکھائی جا رہی ہیں "
            "کیونکہ {ui_lang} میں تصدیق شدہ طبی ترجمہ دستیاب نہیں ہے۔"
        ),
        "ai_disclaimer": (
            "یہ صرف آسانی سے سمجھنے کے لیے اے آئی کی سادہ وضاحت ہے۔ یہ اصل منظور شدہ ہدایات یا "
            "ہنگامی خدمات کا متبادل نہیں ہے۔"
        ),
        "non_clearance_notice": (
            "اہم: کسی خطرے کی علامت کا ظاہر نہ ہونا اس بات کی ضمانت نہیں کہ صورتحال محفوظ ہے۔ "
            "شک کی صورت میں فوری طور پر طبی ماہر سے رجوع کریں۔"
        ),
    },
    "ur_roman": {
        # Planned future language support; safely falls back to English where keys are omitted.
        "app_title": "First-Aid AI Response",
        "reset_button": "Session Reset Karein",
        "language_label": "Interface Zaban",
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
