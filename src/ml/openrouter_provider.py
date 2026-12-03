"""
OpenRouter API Provider für PDF Sortier Meister

OpenRouter (openrouter.ai) bündelt viele Modelle (OpenAI, Anthropic, Google,
Meta, Mistral, ...) hinter einer OpenAI-kompatiblen API. Daher wird hier nur
die Basis-URL und das Modell-Mapping gegenüber dem OpenAI-Provider angepasst.

GPL-3.0-or-later - Copyright (c) 2026
"""

import json
import threading
import urllib.request

from src.ml.llm_provider import modell_versteht_bilder
from src.ml.openai_provider import OpenAIProvider

# Modelle -> Eingabearten (``architecture.input_modalities``) aus GET /api/v1/models,
# einmal je Programmlauf geladen. ``None`` = noch nicht geladen, ``{}`` = Abruf fehlgeschlagen.
_EINGABEARTEN: dict[str, list[str]] | None = None
_EINGABEARTEN_SPERRE = threading.Lock()


def _lade_eingabearten(url: str, timeout: float = 5.0) -> dict[str, list[str]]:
    """Fragt die oeffentliche Modellliste von OpenRouter ab (kein API-Key noetig)."""
    req = urllib.request.Request(url, headers={"User-Agent": "PDF-Sortmeister"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        daten = json.loads(resp.read().decode("utf-8"))
    ergebnis: dict[str, list[str]] = {}
    for m in daten.get("data") or []:
        mid = str(m.get("id") or "").strip().lower()
        arten = (m.get("architecture") or {}).get("input_modalities")
        if mid and isinstance(arten, list):
            ergebnis[mid] = [str(a).lower() for a in arten]
    return ergebnis


def openrouter_eingabearten(modell: str, url: str = "https://openrouter.ai/api/v1/models") -> list[str] | None:
    """Eingabearten eines OpenRouter-Modells laut OpenRouter, oder ``None`` (unbekannt / offline)."""
    global _EINGABEARTEN
    with _EINGABEARTEN_SPERRE:
        if _EINGABEARTEN is None:
            try:
                _EINGABEARTEN = _lade_eingabearten(url)
            except Exception:  # noqa: BLE001 - offline o. ae.: Namensregel bleibt
                _EINGABEARTEN = {}
        tabelle = _EINGABEARTEN
    return tabelle.get((modell or "").strip().lower())


class OpenRouterProvider(OpenAIProvider):
    """LLM-Provider für OpenRouter (OpenAI-kompatible API)."""

    API_NAME = "OpenRouter"
    BASE_URL = "https://openrouter.ai/api/v1"
    CHAT_COMPLETIONS_URL = f"{BASE_URL}/chat/completions"

    # Modell-IDs bei OpenRouter haben immer die Form "<anbieter>/<modell>".
    MODELS = {
        "openai/gpt-4.1-nano": "openai/gpt-4.1-nano",
        "openai/gpt-4.1-mini": "openai/gpt-4.1-mini",
        "openai/gpt-4o-mini": "openai/gpt-4o-mini",
        "anthropic/claude-3.5-haiku": "anthropic/claude-3.5-haiku",
        "anthropic/claude-sonnet-4": "anthropic/claude-sonnet-4",
        "google/gemini-2.5-flash": "google/gemini-2.5-flash",
        "meta-llama/llama-3.1-70b-instruct": "meta-llama/llama-3.1-70b-instruct",
        "mistralai/mistral-small": "mistralai/mistral-small",
    }

    DEFAULT_MODEL = "openai/gpt-4.1-nano"

    def _initialize_client(self):
        """Initialisiert den OpenAI-kompatiblen Client mit OpenRouter-URL."""
        if not self.config.api_key:
            return

        try:
            import openai
            self._openai = openai
            self._client = openai.OpenAI(
                api_key=self.config.api_key,
                base_url=self.BASE_URL,
            )
        except ImportError:
            print("Warnung: openai Paket nicht installiert. "
                  "Installieren mit: pip install openai")
            self._client = None
        except Exception as e:
            print(f"Fehler bei {self.API_NAME}-Initialisierung: {e}")
            self._client = None

    # Reasoning-Modelle (GLM-5.x, DeepSeek-R1, ...) denken bei der kurzen
    # Dateinamen-/Metadaten-Aufgabe sonst tausende Tokens lang - langsam und
    # bei kleinem max_tokens kommt gar kein Text mehr. "low" begrenzt das
    # Nachdenken (gemessen: 3-4 s statt 10-18 s, gleiche Qualitaet). Modelle
    # ohne Reasoning ignorieren den Parameter; lehnt eines ihn ab, wiederholt
    # OpenAIProvider._create_chat_completion den Aufruf ohne ihn.
    REASONING_EFFORT = "low"

    def _extra_request_kwargs(self) -> dict:
        return {"extra_body": {"reasoning": {"effort": self.REASONING_EFFORT}}}

    def _get_model_id(self) -> str:
        """OpenRouter-IDs werden unverändert durchgereicht ("anbieter/modell")."""
        model = (self.config.model or "").strip()
        return model if model else self.DEFAULT_MODEL

    def supports_vision(self) -> bool:
        """Bildfaehigkeit nach den Modell-Metadaten von OpenRouter (``input_modalities``).

        Die Namensregel (``modell_versteht_bilder``) kennt neue Modelle wie
        ``qwen/qwen4-max`` nicht; OpenRouter meldet dort ``["text", "image", ...]``.
        Nur wenn die Liste nicht erreichbar ist oder das Modell fehlt, gilt die Namensregel.
        """
        modell = self._get_model_id()
        arten = openrouter_eingabearten(modell, f"{self.BASE_URL}/models")
        if arten is not None:
            return "image" in arten
        return modell_versteht_bilder(modell)

    # Werkzeuge im Chat (Issue #166/#167): geerbt von OpenAIProvider bzw.
    # OpenAIWerkzeugMixin. OpenRouter meldet fehlende Werkzeugunterstuetzung
    # als HTTP 404 "No endpoints found that support tool use" - der Mixin
    # merkt sich das und unterstuetzt_werkzeuge() sagt danach Nein.
