"""Server-side Translation Service for Multilingual Customer Support.

Supports:
- Google Cloud Translation API (v2 REST / Basic) using server-side credentials
- High-fidelity LLM Fallback (Google Gemini / OpenAI)
- Automatic language detection (English, Hindi, Spanish, etc.)
- Uncertainty and translation failure detection with automatic human escalation
"""

import os
import re
import asyncio
from typing import Any, Dict, List, Optional, Tuple
import httpx

from src.config.settings import settings
from src.system.logs import logger


class TranslationResult:
    """Represents the outcome of a server-side translation."""

    def __init__(
        self,
        original_text: str,
        translated_text: str,
        source_language: str,
        target_language: str,
        provider: str,
        confidence: float = 1.0,
        success: bool = True,
        error: Optional[str] = None,
    ):
        self.original_text = original_text
        self.translated_text = translated_text
        self.source_language = source_language
        self.target_language = target_language
        self.provider = provider
        self.confidence = confidence
        self.success = success
        self.error = error

    def to_dict(self) -> Dict[str, Any]:
        return {
            "original_text": self.original_text,
            "translated_text": self.translated_text,
            "source_language": self.source_language,
            "target_language": self.target_language,
            "provider": self.provider,
            "confidence": self.confidence,
            "success": self.success,
            "error": self.error,
        }


class TranslationService:
    """Enterprise server-side translation service.
    
    Credentials stay strictly server-side. Browser code never receives API keys.
    """

    SUPPORTED_LANGUAGES = {
        "en": "English",
        "hi": "हिन्दी (Hindi)",
        "es": "Español (Spanish)",
    }

    # Canned human escalation prompts per language
    HUMAN_HELP_PROMPTS = {
        "en": {
            "uncertainty": "I want to be sure you receive exact information. Since this inquiry may require human verification, would you like to connect with a support specialist?",
            "translation_failure": "We encountered difficulty translating this message accurately. Would you like to connect directly with a human support agent?",
            "user_request": "Connecting you with our support team right away. A human representative will assist you.",
            "button_label": "Connect with Human Agent",
        },
        "hi": {
            "uncertainty": "मैं यह सुनिश्चित करना चाहता हूँ कि आपको सटीक जानकारी मिले। चूँकि इस सवाल के लिए मानवीय पुष्टि की आवश्यकता हो सकती है, क्या आप किसी सहायता प्रतिनिधि से बात करना चाहेंगे?",
            "translation_failure": "इस संदेश का सटीक अनुवाद करने में समस्या आई है। क्या आप सीधे किसी मानव सहायता एजेंट से जुड़ना चाहते हैं?",
            "user_request": "आपको तुरंत हमारी सहायता टीम से जोड़ा जा रहा है। एक मानव प्रतिनिधि आपकी मदद करेगा।",
            "button_label": "मानव एजेंट से बात करें",
        },
        "es": {
            "uncertainty": "Quiero asegurarme de que recibas información exacta. Debido a que esta consulta puede requerir confirmación humana, ¿te gustaría comunicarte con un especialista de soporte?",
            "translation_failure": "Tuvimos dificultades para traducir este mensaje con precisión. ¿Deseas conectarte directamente con un agente de soporte humano?",
            "user_request": "Conectándote con nuestro equipo de atención de inmediato. Un representante humano te atenderá.",
            "button_label": "Conectar con agente humano",
        },
    }

    UNCERTAINTY_INDICATORS = [
        r"\bi\s*(?:don'?t|do\s*not)\s*know\b",
        r"\bi\s*(?:am|'m)\s*not\s*sure\b",
        r"\bunable\s*to\s*(?:find|verify|locate|confirm)\b",
        r"\bcannot\s*(?:find|verify|locate|confirm|access)\b",
        r"\bcan'?t\s*(?:find|verify|locate|confirm|access)\b",
        r"\bnot\s*(?:certain|confident|available)\b",
        r"\bhuman\s*(?:agent|support|representative|help)\b",
        r"\bcontact\s*(?:our|the)\s*support\s*team\b",
        r"\bapologies[,\s]+(?:i|we)\s*cannot\b",
        r"मुझे\s*नहीं\s*पता",
        r"मुझे\s*यकीन\s*नहीं\s*है",
        r"मानव\s*सहायता",
        r"no\s*estoy\s*segur[oa]",
        r"no\s*puedo\s*(?:encontrar|verificar|confirmar)",
        r"agente\s*humano",
    ]

    HUMAN_REQUEST_INDICATORS = [
        r"\b(?:talk|speak)\s*to\s*(?:a\s*)?(?:human|person|agent|representative|someone)\b",
        r"\bhuman\s*(?:help|support|agent|rep)\b",
        r"\bconnect\s*me\s*to\s*(?:a\s*)?(?:human|person|agent)\b",
        r"\btransfer\s*me\b",
        r"\bescalat(?:e|ion)\b",
        r"इंसान\s*से\s*बात",
        r"मानव\s*सहायता",
        r"असली\s*व्यक्ति",
        r"hablar\s*con\s*(?:un\s*)?(?:humano|persona|agente|representante)",
        r"atenci[oó]n\s*humana",
    ]

    def __init__(self):
        pass

    def _get_api_key(self) -> str:
        """Fetch Google Cloud Translation API key from server environment."""
        return (
            os.getenv("GOOGLE_TRANSLATE_API_KEY")
            or os.getenv("GOOGLE_CLOUD_TRANSLATE_API_KEY")
            or getattr(settings, "GOOGLE_TRANSLATE_API_KEY", "")
            or ""
        )

    def detect_language_simple(self, text: str) -> str:
        """Heuristic language detection for instant response."""
        if not text or not text.strip():
            return "en"

        # Check for Devanagari script (Hindi)
        if re.search(r"[\u0900-\u097F]", text):
            return "hi"

        # Check for Spanish characteristic marks & high-frequency words
        spanish_pattern = r"(?:¿|¡|[áéíóúüñÁÉÍÓÚÜÑ]|\b(?:el|la|los|las|un|una|unos|unas|por|para|con|pero|como|donde|cuando|hola|gracias|pedido|ayuda|ayudar)\b)"
        if re.search(spanish_pattern, text, re.IGNORECASE):
            return "es"

        return "en"

    async def translate_via_google_cloud(
        self,
        text: str,
        target_language: str,
        source_language: Optional[str] = None,
    ) -> Optional[TranslationResult]:
        """Translate text using Google Cloud Translation Basic (v2 REST API)."""
        api_key = self._get_api_key()
        if not api_key:
            return None

        url = "https://translation.googleapis.com/language/translate/v2"
        params = {"key": api_key}
        payload = {
            "q": [text],
            "target": target_language,
            "format": "text",
        }
        if source_language:
            payload["source"] = source_language

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, params=params, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    translations = data.get("data", {}).get("translations", [])
                    if translations:
                        first = translations[0]
                        trans_text = first.get("translatedText", text)
                        detected = first.get("detectedSourceLanguage", source_language or "en")
                        logger.info(
                            "google_cloud_translate_success",
                            source_language=detected,
                            target_language=target_language,
                            text_length=len(text),
                        )
                        return TranslationResult(
                            original_text=text,
                            translated_text=trans_text,
                            source_language=detected,
                            target_language=target_language,
                            provider="google-cloud-translate",
                            confidence=0.98,
                            success=True,
                        )
                else:
                    logger.warning(
                        "google_cloud_translate_http_error",
                        status_code=resp.status_code,
                        body=resp.text[:200],
                    )
        except Exception as e:
            logger.error("google_cloud_translate_exception", error=str(e))

        return None

    async def translate_via_llm_fallback(
        self,
        text: str,
        target_language: str,
        source_language: Optional[str] = None,
    ) -> Optional[TranslationResult]:
        """Translate text using Gemini / OpenAI LLM fallback when Google Cloud Translation is not keyed."""
        llm_api_key = settings.LLM_API_KEY
        if not llm_api_key:
            return None

        target_name = self.SUPPORTED_LANGUAGES.get(target_language, target_language)

        prompt = (
            f"You are a professional real-time customer support translator.\n"
            f"Translate the following text accurately into {target_name} ({target_language}).\n"
            f"Rules:\n"
            f"1. Preserve formatting, order numbers, tracking numbers, currency signs, and names exactly.\n"
            f"2. Keep a natural, polite customer support tone.\n"
            f"3. Return ONLY the raw translation with NO introductory remarks, notes, or quotation marks.\n\n"
            f"Text to translate:\n{text}"
        )

        try:
            is_gemini = settings.LLM_PROVIDER == "gemini"
            base_url = (
                "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
                if is_gemini
                else "https://api.openai.com/v1/chat/completions"
            )
            model_name = settings.DEFAULT_LLM_MODEL or ("gemini-3.5-flash-lite" if is_gemini else "gpt-4o-mini")

            headers = {
                "Authorization": f"Bearer {llm_api_key}",
                "Content-Type": "application/json",
            }
            body = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": "You are a professional customer support translator."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.1,
                "max_tokens": 1500,
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(base_url, headers=headers, json=body)
                if resp.status_code == 200:
                    data = resp.json()
                    translated = data["choices"][0]["message"]["content"].strip()
                    detected = source_language or self.detect_language_simple(text)
                    logger.info(
                        "llm_translate_success",
                        source_language=detected,
                        target_language=target_language,
                        provider="gemini-llm-fallback",
                    )
                    return TranslationResult(
                        original_text=text,
                        translated_text=translated,
                        source_language=detected,
                        target_language=target_language,
                        provider="gemini-llm-fallback",
                        confidence=0.92,
                        success=True,
                    )
                else:
                    logger.warning("llm_translate_http_error", status_code=resp.status_code, body=resp.text[:200])
        except Exception as e:
            logger.error("llm_translate_exception", error=str(e))

        return None

    async def translate(
        self,
        text: str,
        target_language: str,
        source_language: Optional[str] = None,
    ) -> TranslationResult:
        """Translate text with multi-tier failover:
        1. Same language check (identity)
        2. Google Cloud Translation API (server-side credentials)
        3. LLM Fallback (Google Gemini / OpenAI)
        4. Safe identity fallback if all services are unreachable
        """
        clean_text = (text or "").strip()
        if not clean_text:
            return TranslationResult(
                original_text=text,
                translated_text="",
                source_language=source_language or "en",
                target_language=target_language,
                provider="identity",
                success=True,
            )

        detected_source = source_language or self.detect_language_simple(clean_text)

        # Optimization: if source == target, no translation needed
        if detected_source == target_language:
            return TranslationResult(
                original_text=clean_text,
                translated_text=clean_text,
                source_language=detected_source,
                target_language=target_language,
                provider="identity",
                confidence=1.0,
                success=True,
            )

        # Tier 1: Try Google Cloud Translation Basic REST API
        gcloud_res = await self.translate_via_google_cloud(clean_text, target_language, detected_source)
        if gcloud_res and gcloud_res.success:
            return gcloud_res

        # Tier 2: Try LLM translation fallback (Gemini/OpenAI)
        llm_res = await self.translate_via_llm_fallback(clean_text, target_language, detected_source)
        if llm_res and llm_res.success:
            return llm_res

        # Tier 3: Failure fallback
        logger.warning(
            "translation_services_unavailable",
            source_language=detected_source,
            target_language=target_language,
        )
        return TranslationResult(
            original_text=clean_text,
            translated_text=clean_text,
            source_language=detected_source,
            target_language=target_language,
            provider="fallback-identity",
            confidence=0.3,
            success=False,
            error="Translation provider unavailable. Original text preserved.",
        )

    def evaluate_human_escalation(
        self,
        user_message: str,
        agent_reply: str,
        target_language: str,
        translation_failed: bool = False,
    ) -> Tuple[bool, Optional[str], Optional[str], Optional[str]]:
        """Evaluate if human agent intervention is warranted.
        
        Returns:
            (human_help_offered, reason, prompt_text, button_label)
        """
        lang = target_language if target_language in self.HUMAN_HELP_PROMPTS else "en"
        prompts = self.HUMAN_HELP_PROMPTS[lang]

        # Case 1: Translation failure
        if translation_failed:
            return (
                True,
                "translation_failure",
                prompts["translation_failure"],
                prompts["button_label"],
            )

        # Case 2: Customer explicitly asked for a human
        for pattern in self.HUMAN_REQUEST_INDICATORS:
            if re.search(pattern, user_message, re.IGNORECASE):
                return (
                    True,
                    "user_requested_human",
                    prompts["user_request"],
                    prompts["button_label"],
                )

        # Case 3: Agent reply exhibits uncertainty or inability to answer
        for pattern in self.UNCERTAINTY_INDICATORS:
            if re.search(pattern, agent_reply, re.IGNORECASE):
                return (
                    True,
                    "uncertain_answer",
                    prompts["uncertainty"],
                    prompts["button_label"],
                )

        return (False, None, None, None)


# Global singleton
translation_service = TranslationService()
