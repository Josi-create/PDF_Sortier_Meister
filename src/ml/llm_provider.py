"""
LLM Provider-Abstraktion für PDF Sortier Meister

Bietet eine einheitliche Schnittstelle für verschiedene LLM-Anbieter
(Claude, OpenAI, etc.) zur Klassifikation und Benennung von PDFs.

GPL-3.0-or-later - Copyright (c) 2026
"""

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Any
from enum import Enum
from src.core import ki_sprache
from src.i18n import tr


# Provider, die Dokumenteninhalte an externe (Cloud-)Dienste uebertragen.
CLOUD_PROVIDERS = frozenset({"claude", "openai", "poe", "openrouter", "ollama_cloud"})


_TITLE_TOKENS = {
    "dr", "prof", "med", "dent", "vet", "dipl", "ing", "mag", "phil", "rer",
    "nat", "jur", "pol", "oec", "h.c", "hc", "mba", "msc", "bsc", "ma", "ba",
    "ll.m", "llm", "habil", "univ", "priv", "doz", "pd", "dds", "phd",
}


def derive_initials(full_name: str, max_letters: int = 3) -> str:
    """Leitet Initialen aus einem Namen ab: "Dr. med. Jonas Huber-Weber" -> "JHW".

    Titel (Dr., Prof., med. ...) werden uebersprungen, Bindestrich-Namen
    liefern je einen Buchstaben. Umlaute werden zu ASCII (Ä -> A).
    """
    if not full_name:
        return ""
    import re
    import unicodedata
    letters = []
    for token in re.split(r"[\s\-]+", full_name):
        token = token.strip(".,()")
        if not token or token.lower().rstrip(".") in _TITLE_TOKENS:
            continue
        first = unicodedata.normalize("NFKD", token[0])[0]
        first = {"ß": "S"}.get(first, first).upper()
        if first.isalpha():
            letters.append(first)
    if len(letters) < 2:
        return ""
    return "".join(letters[:max_letters])


def is_cloud_provider(provider_type: str) -> bool:
    """True, wenn der Provider Daten an einen externen Dienst sendet."""
    return str(provider_type).lower() in CLOUD_PROVIDERS


# Modellnamen (Teile, kleingeschrieben), die Bilder verstehen (Issue #47: Handschrift per Bilderkennung).
# Ollama und OpenRouter haben keine Eigenschaftsabfrage, die ohne Netz funktioniert; deshalb der Namensabgleich.
VISION_MODELL_TEILE = (
    "claude", "gpt-4o", "gpt-4.1", "gpt-4-turbo", "gpt-4.5", "gpt-5", "o1", "o3", "o4", "gemini", "pixtral",
    "llava", "bakllava", "vision", "-vl", "vl:", "vl-", "qwen2.5vl", "qwen3-vl", "minicpm-v", "moondream",
    "gemma3", "gemma4", "llama4", "llama-4", "mistral-small3", "granite3.2-vision", "internvl", "kimi-k",
)
# Treffer aus der Liste oben, die Bilder trotzdem nicht verstehen (kleine Textmodelle)
VISION_AUSNAHMEN = ("o1-mini", "o1-preview", "o3-mini", "gemma3:1b", "gemma3:270m")


def modell_versteht_bilder(modell: str | None) -> bool:
    """Versteht ein Modell mit diesem Namen vermutlich Bilder (Vision)? Grobe Namensregel, kein Beweis."""
    name = (modell or "").strip().lower()
    if not name or any(a in name for a in VISION_AUSNAHMEN):
        return False
    return any(t in name for t in VISION_MODELL_TEILE)


# Kanonische Metadaten-Schluessel, wie sie Detail-Panel, Umbenennen-Dialog und
# Datenbank erwarten. Der Prompt fragt teils deutsche Namen ab ("beschreibung",
# "category", "mwst"), und Modelle halten sich unterschiedlich daran - deshalb
# werden alle bekannten Varianten hier auf einen Satz Schluessel abgebildet.
METADATA_KEY_ALIASES: dict[str, str] = {
    "category": "subject",
    "kategorie": "subject",
    "subject": "subject",
    "beschreibung": "description",
    "zusammenfassung": "description",
    "summary": "description",
    "description": "description",
    "mwst": "mwst_satz",
    "mwst_satz": "mwst_satz",
    "mehrwertsteuer": "mwst_satz",
    "vat": "mwst_satz",
    "korrespondent": "korrespondent",
    "absender": "korrespondent",
    "sender": "korrespondent",
    "betrag_netto": "betrag_netto",
    "betrag_brutto": "betrag_brutto",
    "betrag": "betrag",
    "waehrung": "waehrung",
    "währung": "waehrung",
    "currency": "waehrung",
    "iban": "iban",
    "steuerjahr": "steuerjahr",
    "jahr": "steuerjahr",
    "year": "steuerjahr",
    # Dokumentdatum (Issue #132) - Feld "Datum" im Detail-Panel
    "datum": "buchungsdatum",
    "buchungsdatum": "buchungsdatum",
    "dokumentdatum": "buchungsdatum",
    "date": "buchungsdatum",
    "document_date": "buchungsdatum",
    # Schlagwoerter des Nutzers (Issue #231) - nur aus der Liste der schon benutzten
    "schlagwoerter": "schlagwoerter",
    "schlagwörter": "schlagwoerter",
    "schlagworte": "schlagwoerter",
    "tags": "schlagwoerter",
    # Einheit/Verbrauchsstelle und deren Zaehlernummer bzw. Vertragskonto (Issue #257)
    "einheit": "einheit",
    "verbrauchsstelle": "einheit",
    "lieferanschrift": "einheit",
    "lieferadresse": "einheit",
    "einheit_kennung": "einheit_kennung",
    "zaehlernummer": "einheit_kennung",
    "zählernummer": "einheit_kennung",
    "vertragskonto": "einheit_kennung",
    # Frist aus dem Dokument (Issue #393): Tag und kurzer Text ("Einspruch bis")
    "frist": "frist",
    "fristdatum": "frist",
    "frist_datum": "frist",
    "deadline": "frist",
    "frist_text": "frist_text",
    "fristtext": "frist_text",
    "frist_art": "frist_text",
}

# So viele der meistbenutzten Schlagwoerter nennt der Prompt der KI zur Auswahl (Issue #231)
SCHLAGWOERTER_IM_PROMPT = 40

# Feld "korrespondent" (Issue #160): Gegenpartei aus Sicht des Nutzers, Person oder
# Firma/Institution - nie der Nutzer selbst, nie ein Formularverlag. Die Regel steht
# in jedem Metadaten-Prompt (Klassifikation und Dateiname, alle Provider);
# {nutzer} nennt die Namen aus der Konfiguration (_build_korrespondent_regel).
KORRESPONDENT_SCHEMA = "Gegenpartei aus Sicht des Nutzers (Person oder Firma/Institution) oder UNBEKANNT"
KORRESPONDENT_REGEL = """
KORRESPONDENT (genau einer je Dokument):
Der Korrespondent ist die GEGENPARTEI des Dokuments aus Sicht des Nutzers: eine Person oder
eine Firma, Behörde, Praxis bzw. Institution.
- Hat ein Dritter das Dokument an den Nutzer geschickt, ist es der Absender (z.B. Stadtwerke,
  Bank, Finanzamt; Arztbrief an den Nutzer als Patienten -> der Arzt bzw. die Praxis).
- Hat der Nutzer das Dokument verfasst oder ist er Aussteller bzw. Vermieter, ist es die andere
  Partei: der Empfänger, die andere Vertragspartei oder die Person, für die bzw. über die er
  schreibt (Mietvertrag -> der Mieter; Arztbrief, den der Nutzer als Arzt schreibt -> der
  Patient, auch wenn der Brief an einen anderen Arzt geht; Rechnung des Nutzers -> der Kunde).
- Niemals der Nutzer selbst. Niemals ein Formularverlag, eine Druckerei, eine Software oder ein
  Vordruck-Anbieter, dessen Name nur auf dem Formular steht (z.B. "Haus & Grund" im Kopf eines
  Mietvertragsformulars, Zweckform, Avery).
- Personen mit Vor- und Nachnamen, Firmen und Behörden mit ihrem gebräuchlichen Namen, ohne Adresse.
- Ist keine Gegenpartei erkennbar: UNBEKANNT.
{nutzer}
"""

# Platzhalter, die Modelle fuer "nicht vorhanden" liefern - werden verworfen
_UNKNOWN_VALUES = {"", "unbekannt", "unknown", "null", "none", "n/a", "-"}


# Woerter, die einen Steuersatz im Dokument belegen
_MWST_WORDS = re.compile(r"mwst|m\.w\.st|ust\b|u\.st|mehrwertsteuer|umsatzsteuer|vat\b|steuersatz", re.I)


def drop_unsupported_mwst(metadata: dict, document_text: str | None) -> dict:
    """Entfernt einen MwSt-Satz, der im Dokumenttext nicht vorkommt.

    Kleine Modelle uebernehmen gern einen Beispielwert (frueher stand ``7`` im
    Prompt-Schema) oder raten 19 %. Der Satz bleibt nur, wenn ``<Satz> %`` im
    Text steht oder das Dokument ueberhaupt von Steuer spricht (dann kann das
    Modell ihn aus einer Tabelle gelesen haben). Ohne Text: unveraendert.
    """
    if not isinstance(metadata, dict) or document_text is None:
        return metadata
    rate = metadata.get("mwst_satz")
    if rate in (None, ""):
        return metadata
    m = re.search(r"\d+(?:[.,]\d+)?", str(rate))
    if not m:
        return metadata
    number = m.group(0).replace(",", ".").rstrip("0").rstrip(".")
    pattern = re.compile(r"(?<!\d)" + re.escape(number).replace(r"\.", r"[.,]") + r"(?:[.,]0+)?\s*%")
    if pattern.search(document_text) or _MWST_WORDS.search(document_text):
        return metadata
    result = dict(metadata)
    del result["mwst_satz"]
    return result


# Issue #542: Woerter, die einen Nettobetrag im Dokument belegen
_NETTO_WORDS = re.compile(
    r"netto|zzgl|zuz(?:ü|ue|u)gl|exkl|excl|\bnet\b|ohne\s+(?:mwst|ust|umsatzsteuer|mehrwertsteuer)"
    r"|before\s+tax|pre-?tax|subtotal|zwischensumme",
    re.I,
)
# Uebliche Steuersaetze (Prozent) fuer die Probe Brutto/Netto: Deutschland,
# Nachbarlaender und haeufige EU-Saetze
_STEUERSAETZE = (0, 2.5, 2.6, 3.8, 5, 5.5, 6, 7, 8.1, 9, 10, 12, 13, 14, 16, 17, 19, 20, 21, 22, 23, 24, 25, 27)


def _betrag_zahl(wert) -> Optional[float]:
    """Betrag aus einer KI-Angabe ("1116.63", "1.116,63 EUR", 1116.63) oder None."""
    if isinstance(wert, (int, float)):
        return float(wert)
    s = re.sub(r"[^0-9.,-]", "", str(wert or ""))
    if not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if s.count(",") == 1 else s.replace(",", "")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def _passt_zu_steuersatz(netto: float, brutto: float) -> bool:
    """Liegt Brutto/Netto bei einem ueblichen Steuersatz (auf einen Cent gerundet)?"""
    for satz in _STEUERSAETZE:
        if abs(round(netto * (1 + satz / 100), 2) - brutto) <= max(0.02, brutto * 0.0005):
            return True
    return False


def drop_implausible_netto(metadata: dict, document_text: str | None) -> dict:
    """Entfernt einen Nettobetrag, den das Dokument nicht ausweist (Issue #542).

    Kleine Modelle nehmen gern einen Einzelposten ("Verbrauch 3.180 kWh 1.116,63 EUR")
    als Netto. Er bleibt nur, wenn er kleiner als Brutto ist und entweder das Dokument
    von netto spricht ("netto", "zzgl. MwSt", "excl. VAT") oder Brutto/Netto zu einem
    ueblichen Steuersatz passt. Ohne Text: unveraendert.
    """
    if not isinstance(metadata, dict) or document_text is None:
        return metadata
    netto = _betrag_zahl(metadata.get("betrag_netto"))
    if netto is None:
        return metadata
    brutto = _betrag_zahl(metadata.get("betrag_brutto"))
    if brutto is not None and brutto > 0 and netto > 0:
        if netto > brutto:
            plausibel = False
        elif netto == brutto:
            plausibel = True  # steuerfrei oder Kleinunternehmer: ein Betrag fuer beides
        else:
            plausibel = bool(_NETTO_WORDS.search(document_text)) or _passt_zu_steuersatz(netto, brutto)
    else:
        plausibel = bool(_NETTO_WORDS.search(document_text))
    if plausibel:
        return metadata
    result = dict(metadata)
    del result["betrag_netto"]
    return result


# Issue #542: ausdruecklich genannte Verbrauchsstelle / Lieferanschrift im Text
_EINHEIT_LABEL_RE = re.compile(
    r"(?:verbrauchs|liefer|abnahme|entnahme)(?:stelle|anschrift|adresse|ort)"
    r"|mietobjekt|objektanschrift|\bobjekt|liegenschaft",
    re.I,
)
_EINHEIT_WERT_RE = re.compile(r"\s*:\s*([^\n]+)")


def _einheit_im_text(document_text: str) -> str:
    """Straße und Hausnummer hinter "Verbrauchsstelle:", "Lieferanschrift:" usw. (oder "")."""
    for m in _EINHEIT_LABEL_RE.finditer(document_text):
        wert = _EINHEIT_WERT_RE.match(document_text, m.end())
        if not wert:
            continue
        zeile = wert.group(1).strip()
        # "Lindenstraße 8, 12345 Musterstadt" -> "Lindenstraße 8"
        zeile = re.split(r",|\s[-–·|]\s|\s+\d{4,5}\s+\S", zeile, maxsplit=1)[0].strip()
        if re.search(r"[^\W\d_]", zeile) and re.search(r"\d", zeile):
            return zeile
    return ""


def fix_einheit(metadata: dict, document_text: str | None) -> dict:
    """Einheit gegen den Text pruefen (Issue #542).

    - Nennt der Text eine Verbrauchsstelle, Lieferanschrift o. ae. mit Doppelpunkt,
      gilt deren Straße; eine andere Einheit der KI (etwa die Anschrift des
      Absenders) wird ersetzt. Enthaelt die Angabe der KI diese Straße schon
      ("Lindenstraße 8 Whg 2"), bleibt sie.
    - Sonst faellt eine Einheit weg, die nur im Briefkopf (erste drei Zeilen) oder in
      Zeilen mit dem Namen des Korrespondenten steht: das ist die Anschrift des Absenders.
    Ohne Text: unveraendert.
    """
    if not isinstance(metadata, dict) or document_text is None:
        return metadata
    from src.core import einheiten

    ki = einheiten.einheit_schluessel(metadata.get("einheit"))
    genannt = _einheit_im_text(document_text)
    if genannt:
        if ki and einheiten.einheit_schluessel(genannt) in ki:
            return metadata
        result = dict(metadata)
        result["einheit"] = genannt
        return result
    if not ki:
        return metadata
    zeilen = [z for z in document_text.splitlines() if z.strip()]
    fundstellen = [i for i, z in enumerate(zeilen) if ki in einheiten.einheit_schluessel(z)]
    if not fundstellen:
        return metadata
    name = str(metadata.get("korrespondent") or "")
    namenswort = next((w for w in re.findall(r"[^\W\d_]{4,}", name)), "").casefold()

    def absender_zeile(i: int) -> bool:
        return i < 3 or (bool(namenswort) and namenswort in zeilen[i].casefold())

    if all(absender_zeile(i) for i in fundstellen):
        result = dict(metadata)
        del result["einheit"]
        return result
    return metadata


def normalize_metadata_date(metadata: dict) -> dict:
    """Bringt ``buchungsdatum`` auf ``JJJJ-MM-TT``; Unlesbares faellt weg (Issue #132).

    Modelle liefern das Datum mal als "12.03.2004", mal als "2004-03-12" -
    das Feld "Datum" und die Platzhalter erwarten ISO.
    """
    if not isinstance(metadata, dict) or "buchungsdatum" not in metadata:
        return metadata
    from src.core.document_date import parse_user_date

    result = dict(metadata)
    iso = parse_user_date(str(result.get("buchungsdatum") or ""))
    if iso:
        result["buchungsdatum"] = iso
    else:
        del result["buchungsdatum"]
    return result


def normalize_metadata_frist(metadata: dict) -> dict:
    """Bringt ``frist`` auf ``JJJJ-MM-TT`` und ``frist_text`` auf eine kurze Zeile (Issue #393).

    Eine unlesbare Frist faellt weg, ein Text ohne Frist ebenso.
    """
    if not isinstance(metadata, dict) or not ("frist" in metadata or "frist_text" in metadata):
        return metadata
    from src.core import fristen
    from src.core.document_date import parse_user_date

    result = dict(metadata)
    iso = parse_user_date(str(result.pop("frist", "") or ""))
    text = fristen.text_saeubern(result.pop("frist_text", ""))
    if iso:
        result["frist"] = iso
        if text:
            result["frist_text"] = text
    return result


def normalize_llm_metadata(metadata) -> dict:
    """Bildet LLM-Metadaten auf die kanonischen Schluessel ab.

    - Alias-Schluessel (``beschreibung`` -> ``description``, ``category`` ->
      ``subject``, ``mwst`` -> ``mwst_satz``, ...) werden umbenannt; ein bereits
      vorhandener kanonischer Wert hat Vorrang.
    - Platzhalter wie ``UNBEKANNT``/``null`` und leere Werte fallen weg.
    - Unbekannte Schluessel bleiben unveraendert erhalten; Werte werden nicht
      umgedeutet (``betrag`` bleibt ``betrag``, kein Raten ob netto/brutto).

    Gibt bei Nicht-Dicts ein leeres Dict zurueck.
    """
    if not isinstance(metadata, dict):
        return {}
    result: dict = {}

    def _canonical(key) -> str:
        k = str(key).strip().lower()
        return METADATA_KEY_ALIASES.get(k, key)

    # Kanonische Schluessel zuerst verarbeiten, damit sie unabhaengig von der
    # Reihenfolge im JSON Vorrang vor Alias-Schluesseln haben.
    ordered = sorted(
        metadata.items(),
        key=lambda kv: 0 if str(kv[0]).strip().lower() == _canonical(kv[0]) else 1,
    )
    for key, value in ordered:
        if value is None:
            continue
        if isinstance(value, str):
            value = value.strip()
            if value.lower() in _UNKNOWN_VALUES:
                continue
        canonical = _canonical(key)
        if canonical == "subject":
            # Nur eine Kategorie: keine abgeschriebene Auswahlliste, keine Mengen-Textform
            from src.core.metadata_choices import clean_category
            value = clean_category(value)
            if not value:
                continue
        if canonical == "schlagwoerter":
            # Issue #231: nur schon benutzte Schlagwoerter, in deren Schreibweise - kein Wildwuchs
            from src.core import schlagwoerter as schlagwort_regeln
            value = schlagwort_regeln.als_text(
                schlagwort_regeln.nur_bekannte(value, schlagwort_regeln.benutzte()))
            if not value:
                continue
        if canonical in ("einheit", "einheit_kennung"):
            # Issue #257: einzeilig; Modelle liefern die Zaehlernummer mitunter als Zahl
            from src.core import einheiten
            value = einheiten.saeubern(value)
            if not value:
                continue
        if canonical in result and result[canonical] not in (None, ""):
            continue  # kanonischer Wert war zuerst da / hat Vorrang
        result[canonical] = value
    return result


class LLMProviderType(Enum):
    """Unterstützte LLM-Anbieter."""
    CLAUDE = "claude"
    OPENAI = "openai"
    POE = "poe"  # Poe.com - Zugang zu vielen Modellen
    OPENROUTER = "openrouter"  # OpenRouter.ai - viele Modelle, OpenAI-kompatibel
    OLLAMA = "ollama"  # Lokaler Ollama-Server (kein API-Key noetig)
    OLLAMA_CLOUD = "ollama_cloud"  # Ollama-Modelle in der Cloud (ollama.com, API-Key)
    STRATA = "strata"  # Lokaler Strata-Server (OpenAI-kompatibel, eigener Key)
    LMSTUDIO = "lmstudio"  # Lokales LM Studio (OpenAI-kompatibel, kein Key)
    NONE = "none"  # Kein LLM verwenden


@dataclass
class LLMResponse:
    """Antwort eines LLM-Providers."""
    success: bool
    folder_suggestion: Optional[str] = None  # Vorgeschlagener Ordnername
    folder_reason: Optional[str] = None  # Begründung für Ordner
    filename_suggestion: Optional[str] = None  # Vorgeschlagener Dateiname
    filename_reason: Optional[str] = None  # Begründung für Dateiname
    confidence: float = 0.0  # 0.0 - 1.0
    error_message: Optional[str] = None
    tokens_used: int = 0
    # Metadaten-Felder (Phase 16)
    metadata: Optional[dict] = None  # Extrahierte Metadaten


@dataclass
class LLMConfig:
    """Konfiguration für einen LLM-Provider."""
    api_key: str
    model: str
    max_tokens: int = 2000  # Reasoning-Modelle brauchen Luft fuers Nachdenken
    temperature: float = 0.3  # Niedrig für konsistente Antworten
    text_limit: int = 1500  # Max. Zeichen die an LLM gesendet werden
    # Optional: Basis-URL fuer lokale/selbst-gehostete Provider (z.B. Ollama).
    # Bei Cloud-Providern bleibt der Wert leer und wird ignoriert.
    base_url: str = ""
    # Kontext-Fenster des Modells in Tokens. Wird fuer RAG-Budget-Berechnungen
    # verwendet (Phase 19 / RAG-Chat, M1). Default 8000 ist ein konservativer
    # Wert, der mit lokalen 8B-Modellen und kleinen Cloud-Modellen funktioniert.
    context_window: int = 8000


# --------------------------------------------------------------------------- #
# Werkzeuge im Chat (Issue #166/#167, Phase 2)
#
# Provider-neutrale Datentypen fuer die Werkzeug-Schleife des RAG-Controllers.
# Jeder Provider uebersetzt sie in sein Drahtformat (Ollama/OpenAI: "tools" +
# "tool_calls", Claude: "tools" + "tool_use"/"tool_result").
#
# Nachrichtenformat (``nachrichten`` in ``chat_mit_werkzeugen``), eine Liste von
# Dicts in Gespraechsreihenfolge:
#
#   {"role": "system",    "content": str}
#   {"role": "user",      "content": str}
#   {"role": "assistant", "content": str, "aufrufe": list[WerkzeugAufruf],
#                         "roh": Any}          # roh = WerkzeugAntwort.roh derselben Antwort
#   {"role": "tool",      "content": str, "aufruf_id": str, "name": str}
#
# Eine Assistentennachricht mit ``aufrufe`` ist die Antwort des Modells, auf die
# die ``tool``-Nachrichten (eine je Aufruf, gleiche ``aufruf_id``) folgen. Liegt
# ``roh`` vor, schickt der Provider seine eigene Rohnachricht unveraendert
# zurueck (Claude braucht die Inhaltsbloecke, OpenAI die tool_calls mit Ids);
# fehlt ``roh``, baut er die Nachricht aus ``content`` und ``aufrufe`` nach.
# --------------------------------------------------------------------------- #


@dataclass
class Werkzeug:
    """Beschreibung eines Werkzeugs fuer das Modell.

    Attributes:
        name: Funktionsname, nur ``[a-z_]``; so ruft das Modell das Werkzeug auf.
        beschreibung: Wann und wie das Werkzeug zu benutzen ist (Deutsch).
        parameter: JSON-Schema der Argumente (``{"type": "object",
            "properties": {...}, "required": [...]}``).
    """

    name: str
    beschreibung: str
    parameter: dict


@dataclass
class WerkzeugAufruf:
    """Ein vom Modell gewuenschter Werkzeugaufruf.

    Attributes:
        name: Werkzeugname.
        argumente: Argumente als Dict (Provider parsen JSON-Strings vorher).
        id: Kennung des Aufrufs vom Provider (OpenAI ``tool_call_id``, Claude
            ``tool_use.id``). Ollama vergibt keine; der Provider setzt dann
            eine fortlaufende Kennung wie ``"aufruf_1"``.
    """

    name: str
    argumente: dict
    id: str = ""


@dataclass
class WerkzeugAntwort:
    """Antwort des Modells in der Werkzeug-Schleife.

    Attributes:
        text: Antworttext; ohne ``aufrufe`` die endgueltige Antwort.
        aufrufe: Gewuenschte Werkzeugaufrufe (leer = fertig).
        roh: Rohnachricht des Providers (Assistentennachricht), die der
            Controller unter ``"roh"`` in die naechste Assistentennachricht
            legt, damit der Provider sie unveraendert zurueckschicken kann.
        fehler: Fehlertext; leer = ok. Enthaelt bei fehlender
            Werkzeugunterstuetzung des Modells ``"Werkzeuge"`` im Text, damit
            der Controller auf den Weg ohne Werkzeuge zurueckfaellt.
    """

    text: str = ""
    aufrufe: list = field(default_factory=list)
    roh: Any = None
    fehler: str = ""
    # Der Text endet am Token-Limit (finish_reason "length"), ist also unvollstaendig
    abgeschnitten: bool = False


class LLMProvider(ABC):
    """
    Abstrakte Basisklasse für LLM-Provider.

    Definiert die Schnittstelle, die alle LLM-Provider implementieren müssen.
    """

    def __init__(self, config: LLMConfig):
        """
        Initialisiert den Provider.

        Args:
            config: Konfiguration mit API-Key und Modell
        """
        self.config = config
        self._client = None

    @abstractmethod
    def _initialize_client(self):
        """Initialisiert den API-Client. Wird von Subklassen implementiert."""
        pass

    @abstractmethod
    def classify_document(
        self,
        text: str,
        available_folders: list[str],
        keywords: list[str] = None,
        detected_date: str = None,
    ) -> LLMResponse:
        """
        Klassifiziert ein Dokument und schlägt einen Zielordner vor.

        Args:
            text: Extrahierter Text aus dem Dokument (gekürzt)
            available_folders: Liste der verfügbare Zielordner
            keywords: Erkannte Schlüsselwörter
            detected_date: Erkanntes Datum im Dokument

        Returns:
            LLMResponse mit Ordnervorschlag und Begründung
        """
        pass

    @abstractmethod
    def suggest_filename(
        self,
        text: str,
        current_filename: str,
        keywords: list[str] = None,
        detected_date: str = None,
        target_folder: str = None,
        file_date: str = None,
        examples: list[str] | None = None,
        source_folder: str | None = None,
        similar_info: str = "",
    ) -> LLMResponse:
        """
        Schlägt einen Dateinamen für das Dokument vor.

        Args:
            text: Extrahierter Text aus dem Dokument (gekürzt)
            current_filename: Aktueller Dateiname
            keywords: Erkannte Schlüsselwörter
            detected_date: Erkanntes Datum im Dokument
            target_folder: Zielordner (falls bekannt)
            file_date: Änderungsdatum der Datei (Fallback wenn kein Datum im Dokument)
            examples: Dateinamen, die der Nutzer fuer aehnliche Dokumente gewaehlt hat
            source_folder: Name des Ordners, in dem die PDF liegt (Hinweis, Issue #132)
            similar_info: Prompt-Abschnitt mit Ablageorten aehnlicher Dokumente
                (siehe :mod:`src.core.similar_documents`), leer = keiner

        Returns:
            LLMResponse mit Dateinamenvorschlag und Begründung
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """
        Prüft, ob der Provider verfügbar ist (API-Key vorhanden, etc.).

        Returns:
            True wenn der Provider verwendet werden kann
        """
        pass

    def supports_vision(self) -> bool:
        """Kann dieser Provider mit dem eingestellten Modell Bilder lesen (Issue #47)?

        Der Provider muss ``describe_images`` umsetzen, und der Modellname muss
        zu einem Vision-Modell passen (``modell_versteht_bilder``).
        """
        if type(self).describe_images is LLMProvider.describe_images:
            return False
        getter = getattr(self, "_get_model_id", None)
        modell = getter() if callable(getter) else getattr(self.config, "model", "")
        return modell_versteht_bilder(modell)

    def describe_images(self, images: list[bytes], prompt: str, max_tokens: int = 3000) -> str:
        """Schickt Bilder (JPEG-Bytes) mit einer Anweisung an das Modell und liefert dessen Text.

        Wird fuer "Handschrift mit KI entziffern" gebraucht (Issue #47).
        Provider ohne Bildeingabe lassen die Basis stehen. Bei Fehlern
        (Netz, Schluessel, Modell ohne Bilder) wird ``RuntimeError`` mit
        verstaendlichem Text geworfen.
        """
        raise NotImplementedError(tr("{name} unterstützt keine Bildeingabe.").format(name=type(self).__name__))

    @abstractmethod
    def answer_with_context(
        self,
        system_prompt: str,
        context_docs: list[dict],
        user_question: str,
        max_tokens: int = 1000,
    ) -> str:
        """
        Beantwortet eine Nutzerfrage im Kontext bereitgestellter Dokumente (RAG).

        Wird in Phase 19 (RAG-Chat, M1) eingefuehrt. Die Implementierung
        baut aus ``context_docs`` und dem ``system_prompt`` einen Chat-Request
        an den Provider und liefert die rohe LLM-Antwort als String zurueck
        (inkl. eventueller ``[N]``-Citation-Marker). Das Parsen der
        Citation-Marker uebernimmt spaeter der ``CitationParser`` (M3).

        Args:
            system_prompt: System-Prompt mit Anweisungen + ggf. Citation-Regeln.
            context_docs: Liste von Dicts mit den Feldern
                ``index`` (int, 1-basiert), ``filename``, ``kategorie``,
                ``steuerjahr``, ``betrag``, ``korrespondent`` und
                ``text_snippet``. ``index`` ist der Identifier, auf den
                die ``[N]``-Marker im Antworttext verweisen.
            user_question: Die konkrete Nutzerfrage.
            max_tokens: Max. Tokens fuer die Antwort (Provider-spezifisch).

        Returns:
            Die rohe LLM-Antwort als String. Bei Fehlern sollte ein
            leerer String (oder eine sinnvolle Fehlermeldung als Klartext)
            zurueckgegeben werden.
        """
        pass

    # ------------------------------------------------------------------ #
    # Werkzeuge im Chat (Issue #166/#167, Phase 2)                       #
    # ------------------------------------------------------------------ #

    def unterstuetzt_werkzeuge(self) -> bool:
        """True, wenn :meth:`chat_mit_werkzeugen` fuer dieses Modell brauchbar ist.

        Die Basisklasse sagt Nein. Provider, die Werkzeuge koennen, antworten
        Ja und merken sich fuer die Instanz, wenn der Server bzw. das Modell
        Werkzeuge ablehnt (z.B. HTTP 400 "does not support tools"); danach
        antworten sie Nein, und der Chat laeuft ohne Werkzeuge weiter.
        """
        return False

    def chat_mit_werkzeugen(
        self,
        nachrichten: list[dict],
        werkzeuge: list[Werkzeug],
        max_tokens: int = 1000,
    ) -> WerkzeugAntwort:
        """Ein Schritt der Werkzeug-Schleife: Nachrichten + Werkzeuge -> Antwort.

        Der Controller ruft diese Methode wiederholt: Enthaelt die Antwort
        ``aufrufe``, fuehrt er die Werkzeuge aus, haengt Assistenten- und
        ``tool``-Nachrichten an ``nachrichten`` an und ruft erneut; ohne
        ``aufrufe`` ist ``text`` die Antwort. Nachrichtenformat: siehe
        Modul-Kommentar ueber :class:`Werkzeug`.

        Args:
            nachrichten: Gespraech in Provider-neutraler Form (system, user,
                assistant mit ``aufrufe``/``roh``, tool mit ``aufruf_id``).
            werkzeuge: Verfuegbare Werkzeuge; leere Liste = Antwort ohne
                Werkzeuge erzwingen (letzter Schritt).
            max_tokens: Max. Tokens fuer die Antwort.

        Returns:
            :class:`WerkzeugAntwort`. Verbindungs- und API-Fehler stehen in
            ``fehler`` (keine Exception), damit der Controller zurueckfallen kann.
        """
        return WerkzeugAntwort(fehler=tr("Werkzeuge werden von diesem Provider nicht unterstützt."))

    def _truncate_text(self, text: str, max_chars: int = None) -> str:
        """
        Kürzt Text auf eine maximale Länge für API-Calls.

        Args:
            text: Der zu kürzende Text
            max_chars: Maximale Zeichenanzahl (None = aus Config)

        Returns:
            Gekürzter Text
        """
        if not text:
            return ""

        # Text-Limit aus Config verwenden wenn nicht explizit angegeben
        if max_chars is None:
            max_chars = self.config.text_limit

        if len(text) <= max_chars:
            return text
        # Text kürzen und Hinweis anhängen
        return text[:max_chars] + "\n[... Text gekürzt ...]"

    def _build_classification_prompt(
        self,
        text: str,
        available_folders: list[str],
        keywords: list[str] = None,
        detected_date: str = None,
    ) -> str:
        """
        Erstellt den Prompt für die Dokumentklassifikation.

        Args:
            text: Dokumenttext
            available_folders: Verfügbare Ordner
            keywords: Schlüsselwörter
            detected_date: Erkanntes Datum im Dokument

        Returns:
            Formatierter Prompt (JSON Format gefordert)
        """
        folder_list = "\n".join(f"- {folder}" for folder in available_folders)

        keyword_info = ""
        if keywords:
            keyword_info = f"\nErkannte Schlüsselwörter: {', '.join(keywords)}"

        date_info = ""
        if detected_date:
            date_info = f"\nErkanntes Datum im Dokument: {detected_date}"

        korrespondent_regel = self._build_korrespondent_regel()
        # Issue #454: Sprache der Vorschlaege (fuer Deutsch bleibt der Prompt unveraendert)
        englisch = ki_sprache.ki_sprache() == ki_sprache.ENGLISCH
        sprach_info = ki_sprache.sprachanweisung('"reason", "category" und "beschreibung"')
        kategorien = ki_sprache.kategorien_text()
        reason_hint = "Short reason in English (max 2 sentences)" if englisch else "Kurze Begründung (max 2 Sätze)"
        summary_hint = ("One-sentence summary of the document, in English" if englisch
                        else "Zusammenfassung des Dokuments in einem Satz")

        return f"""Du bist ein Assistent zum Sortieren von Dokumenten. Analysiere das folgende Dokument und wähle den passendsten Zielordner aus der Liste.

VERFÜGBARE ORDNER:
{folder_list}

DOKUMENTINHALT:
{self._truncate_text(text)}
{keyword_info}{date_info}

AUFGABE:
1. Analysiere den Dokumentinhalt.
2. Wähle den passendsten Ordner aus der Liste (exakter Name).
3. Begründe deine Wahl kurz.
4. Metadaten nur aus dem Dokument: "mwst" nur, wenn der Steuersatz ausdruecklich im Text
   steht, sonst UNBEKANNT; bei Nicht-Rechnungen sind Betraege, mwst und iban UNBEKANNT.
5. "korrespondent" nach der Regel KORRESPONDENT unten.
{korrespondent_regel}{sprach_info}
Antworte AUSSCHLIESSLICH mit einem validen JSON-Objekt im folgenden Format:
{{
  "folder": "Exakter Ordnername aus der Liste oder NULL",
  "reason": "{reason_hint}",
  "confidence": 0.9,
  "metadata": {{
    "category": "genau EINE von: {kategorien}",
    "korrespondent": "{KORRESPONDENT_SCHEMA}",
    "betrag_netto": "123.45 oder UNBEKANNT",
    "betrag_brutto": "123.45 oder UNBEKANNT",
    "waehrung": "Währung der Beträge, wie sie im Dokument steht, als Kürzel ($ = USD, £ = GBP, € = EUR, sonst z.B. CHF) oder UNBEKANNT",
    "mwst": "19 oder 7 oder UNBEKANNT",
    "iban": "IBAN oder UNBEKANNT",
    "steuerjahr": "JJJJ oder UNBEKANNT",
    "beschreibung": "{summary_hint}"
  }}
}}"""

    def _build_filename_prompt(
        self,
        text: str,
        current_filename: str,
        keywords: list[str] = None,
        detected_date: str = None,
        target_folder: str = None,
        file_date: str = None,
        examples: list[str] | None = None,
        source_folder: str | None = None,
        similar_info: str = "",
    ) -> str:
        """
        Erstellt den Prompt für Dateinamenvorschläge.

        Args:
            text: Dokumenttext
            current_filename: Aktueller Dateiname
            keywords: Schlüsselwörter
            detected_date: Erkanntes Datum im Dokument
            target_folder: Zielordner (falls bekannt)
            file_date: Änderungsdatum der Datei (Fallback wenn kein Datum im Dokument)
            examples: Dateinamen aehnlicher Dokumente aus der Historie (Stil-Beispiele)
            source_folder: Name des Quellordners (z.B. "Briefe 2004") als Hinweis
            similar_info: Abschnitt mit Ablageorten aehnlicher Dokumente (fertig
                formatiert); dann fragt das Antwortschema auch nach "zielordner"

        Returns:
            Formatierter Prompt (JSON Format gefordert)
        """
        keyword_info = ""
        if keywords:
            keyword_info = f"\nErkannte Schlüsselwörter: {', '.join(keywords)}"

        date_info = ""
        if detected_date:
            date_info = (
                "\nErkanntes Datum im Dokument (Hinweis aus der Texterkennung, "
                f"bitte am Text pruefen): {detected_date}"
            )

        file_date_info = ""
        if file_date:
            file_date_info = (
                "\nÄnderungsdatum der Datei (Scandatum; nur Notloesung, falls das "
                f"Dokument selbst kein Datum nennt): {file_date}"
            )

        folder_info = ""
        if target_folder:
            folder_info = f"\nZielordner: {target_folder}"

        # Issue #132: "Briefe 2004" verraet oft das Jahr, wenn OCR das Datum
        # nicht lesen konnte - nur ein Hinweis, der Dokumenttext hat Vorrang
        source_info = ""
        if source_folder:
            source_info = f"\nQuellordner (kann auf Zeitraum oder Thema hinweisen): {source_folder}"

        owner_info = self._build_owner_info()
        korrespondent_regel = self._build_korrespondent_regel()
        pattern_info = self._build_filename_pattern_info()
        from src.core.rename_examples import describe_examples_for_prompt
        examples_info = describe_examples_for_prompt(examples or [])

        # Ablageorte aehnlicher Dokumente: nur dann auch "zielordner" abfragen,
        # sonst raet die KI einen Ordner, den es nicht gibt.
        similar_info = similar_info or ""
        zielordner_field = (
            '\n    "zielordner": "Ablageort wie in den Beispielen, Jahr an dieses Dokument angepasst, oder UNBEKANNT",'
            if similar_info else ""
        )
        # Issue #116: mit Ordnerliste darf die KI auch einen neuen Pfad nennen
        from src.core.neuer_ordner import ORDNERLISTE_KOPF
        if ORDNERLISTE_KOPF in similar_info:
            zielordner_field = (
                '\n    "zielordner": "Ordner aus der Liste in genau dieser Schreibweise (Jahr an dieses '
                'Dokument angepasst); passt keiner: neuer Pfad, der mit einem Zielordner beginnt; sonst UNBEKANNT",'
            )

        # Issue #231: Schlagwoerter nur aus den schon benutzten - ohne solche fragt der Prompt nicht danach
        from src.core import schlagwoerter as schlagwort_regeln
        benutzte = schlagwort_regeln.benutzte(SCHLAGWOERTER_IM_PROMPT)
        schlagwort_info = ""
        schlagwort_field = ""
        if benutzte:
            schlagwort_info = (
                "\nSCHLAGWÖRTER DES NUTZERS (zusätzliche Themen neben dem Ordner, Ebenen mit Schrägstrich):\n"
                + "; ".join(benutzte)
                + "\nNenne unter \"schlagwoerter\" nur Einträge aus dieser Liste, in genau dieser Schreibweise, "
                "und nur, wenn sie eindeutig zum Dokument passen. Erfinde keine neuen.\n"
            )
            schlagwort_field = (
                '\n    "schlagwoerter": ["passende Einträge aus SCHLAGWÖRTER DES NUTZERS; passt keiner: leere Liste"],'
            )

        # Issue #257: bekannte Einheiten (Wohnungen/Verbrauchsstellen) aus frueheren Ablagen
        from src.core import einheiten
        einheit_info = einheiten.fuer_prompt()

        # Issue #393: Frist nur abfragen, wenn der Schalter in den Einstellungen an ist
        from src.core import fristen
        frist_regel = fristen.PROMPT_REGEL if fristen.aktiv() else ""
        frist_field = fristen.PROMPT_FELDER if fristen.aktiv() else ""

        # Issue #454: Sprache der Vorschlaege (fuer Deutsch bleibt der Prompt unveraendert)
        englisch = ki_sprache.ki_sprache() == ki_sprache.ENGLISCH
        sprach_info = ki_sprache.sprachanweisung(
            'den Dateinamen ("filename"), "reason", "category", "beschreibung" und neue Ordnernamen'
        )
        kategorien = ki_sprache.kategorien_text()
        sonstiges = ki_sprache.sonstiges()
        if englisch:
            namensformat = "YYYY-MM-DD_Category_Description.pdf"
            leere_woerter = '"Other", "Unknown", "Document", "Sonstiges", "Unbekannt", "Dokument" oder "Scan"'
            konkrete_namen = "Piano_Sheet_Music_Bach_Prelude, Washing_Machine_Manual"
            name_beispiel = "Suggested_File_Name.pdf"
            reason_hint = "Short reason for the file name, in English"
            summary_hint = "One-sentence summary, in English"
        else:
            namensformat = "YYYY-MM-DD_Kategorie_Beschreibung.pdf"
            leere_woerter = '"Sonstiges", "Unbekannt", "Dokument" oder "Scan"'
            konkrete_namen = "Klaviernoten_Bach_Praeludium, Bedienungsanleitung_Waschmaschine"
            name_beispiel = "Vorgeschlagener_Dateiname.pdf"
            reason_hint = "Kurze Begründung für den Dateinamen"
            summary_hint = "Zusammenfassung in einem Satz"

        return f"""Du bist ein Assistent zum Benennen und Analysieren von Dokumenten. Schlage einen aussagekräftigen Dateinamen vor und extrahiere Metadaten.
{owner_info}
AKTUELLER DATEINAME: {current_filename}

DOKUMENTINHALT:
{self._truncate_text(text)}
{keyword_info}{date_info}{file_date_info}{folder_info}{source_info}
{pattern_info}{examples_info}{similar_info}{schlagwort_info}{einheit_info}

REGELN FÜR DEN DATEINAMEN:
1. Format (falls nicht durch Muster vorgegeben): {namensformat}
2. Nur Buchstaben, Zahlen, Unterstriche und Bindestriche verwenden. Keine Umlaute.
   Leerzeichen nur dort, wo das Muster eines vorgibt.
   Kein Punkt ausser vor .pdf, kein @-Zeichen: keine E-Mail-Adressen, URLs oder Versionsnummern wie 1.2.
3. Maximal 80 Zeichen (ohne .pdf).
4. Datum = Datum des Dokuments selbst (Briefdatum, Rechnungs- oder Ausstellungsdatum),
   nicht Fristen, Faelligkeits-, Gueltigkeits- oder Geburtsdaten. Das erkannte Datum ist
   nur ein Hinweis. Erst wenn das Dokument gar kein Datum nennt, nutze das Scandatum.
   Steuerjahr = Jahr des Dokumentdatums, ausser das Dokument betrifft ausdruecklich ein
   anderes Jahr (z.B. Steuerbescheid fuer 2003).
5. Kontakt/Korrespondent ist immer der NAME einer Person oder Organisation
   (z.B. Karin_Huber, Agentur_fuer_Arbeit, HUK-Coburg), niemals eine E-Mail-Adresse,
   Telefonnummer, IBAN oder Web-Adresse. Steht nur eine E-Mail-Adresse im Dokument,
   leite den Namen daraus ab (karin.huber@example.com -> Karin_Huber).
6. Keine nichtssagenden Woerter wie {leere_woerter}
   im Dateinamen. Passt keine der Standard-Kategorien, benenne konkret, worum es
   geht (z.B. {konkrete_namen}).
   "{sonstiges}" ist nur als Kategorie in den Metadaten erlaubt, nie im Dateinamen.
7. Metadaten nur aus dem Dokument: "mwst" nur, wenn der Steuersatz ausdruecklich im Text
   steht (z.B. "19 % MwSt", "USt 7 %"), sonst UNBEKANNT. Kein Rechnungs-/Beleg-Dokument
   (Brief, Vertrag, Befund, Noten, Anleitung): betrag_netto, betrag_brutto, mwst und iban
   sind UNBEKANNT. Niemals einen Standardwert raten. "betrag_netto" nur, wenn das Dokument
   einen Nettobetrag ausweist (netto, zzgl. MwSt); einzelne Posten wie Verbrauch oder
   Grundpreis sind kein Nettobetrag.
8. Einheit: Nennt das Dokument eine Verbrauchsstelle, Lieferanschrift, Abnahmestelle oder ein
   Objekt (z.B. bei Strom, Gas, Wasser, Nebenkosten, Grundsteuer), ist das die "einheit" - sie
   kann von der Rechnungsanschrift abweichen und zählt dann statt dieser. Kurz: Straße,
   Hausnummer und, falls genannt, Wohnung oder Lage (z.B. "Musterweg 5 Whg 2"), ohne PLZ und Ort.
   "einheit_kennung" ist die Zählernummer dieser Einheit, sonst das Vertragskonto bzw. die
   Vertragsnummer. Nennt das Dokument nichts davon: beide UNBEKANNT, nicht aus der Anschrift raten.
   Die Anschrift des Absenders (Briefkopf, Fußzeile) ist nie die Einheit.
   Weicht die Einheit von der Rechnungsanschrift ab oder gehört das Dokument zu einer oben
   genannten bekannten Einheit des Nutzers, nimm die Wohnung bzw. Lage kurz in den Dateinamen
   auf (z.B. Whg-2), soweit Muster und Beispiele des Nutzers das zulassen.
{frist_regel}{korrespondent_regel}{sprach_info}
Antworte AUSSCHLIESSLICH mit einem validen JSON-Objekt im folgenden Format:
{{
  "filename": "{name_beispiel}",
  "reason": "{reason_hint}",
  "confidence": 0.9,
  "metadata": {{
    "category": "genau EINE von: {kategorien}",
    "korrespondent": "{KORRESPONDENT_SCHEMA}",
    "betrag_netto": "123.45 oder UNBEKANNT",
    "betrag_brutto": "123.45 oder UNBEKANNT",
    "waehrung": "Währung der Beträge, wie sie im Dokument steht, als Kürzel ($ = USD, £ = GBP, € = EUR, sonst z.B. CHF) oder UNBEKANNT",
    "mwst": "19 oder 7 oder UNBEKANNT",
    "iban": "IBAN oder UNBEKANNT",
    "datum": "JJJJ-MM-TT (Datum des Dokuments) oder UNBEKANNT",
    "steuerjahr": "JJJJ oder UNBEKANNT",
    "einheit": "Verbrauchsstelle/Lieferanschrift kurz (Regel 8) oder UNBEKANNT",
    "einheit_kennung": "Zählernummer oder Vertragskonto der Einheit oder UNBEKANNT",{frist_field}{zielordner_field}{schlagwort_field}
    "beschreibung": "{summary_hint}"
  }}
}}"""

    def _build_filename_pattern_info(self) -> str:
        """Erstellt den Muster-Abschnitt fuer den Filename-Prompt.

        Platzhalter-Bedeutungen kommen aus src.core.filename_placeholders,
        damit KI und Einstellungen dieselbe Sprache sprechen.
        """
        try:
            from src.utils.config import get_config
            config = get_config()
            pattern = (config.get("filename_pattern", "") or "").strip()
            initials = (config.get("owner_initials", "") or "").strip()
            owner_name = (config.get("owner_name", "") or "").strip()
        except Exception:
            return ""

        if not pattern:
            return ""

        from src.core.filename_placeholders import describe_for_prompt, migrate_legacy_pattern
        pattern = migrate_legacy_pattern(pattern)
        return describe_for_prompt(pattern, initials or derive_initials(owner_name))

    def _build_korrespondent_regel(self) -> str:
        """Regel KORRESPONDENT fuer alle Metadaten-Prompts (Issue #160).

        Der Korrespondent ist die Gegenpartei aus Sicht des Nutzers, nie der
        Nutzer selbst und nie ein Formularverlag. Die Namen des Nutzers kommen
        aus der Konfiguration (``owner_name``, ``owner_name_variants``,
        ``owner_company``); ohne sie gilt die Regel sinngemaess.
        """
        try:
            from src.core.korrespondenten import owner_namen
            from src.utils.config import get_config
            namen = owner_namen(get_config())
        except Exception:
            namen = []
        if namen:
            nutzer = f'Der Nutzer heißt "{namen[0]}"'
            if len(namen) > 1:
                nutzer += " (auch " + ", ".join(f'"{n}"' for n in namen[1:]) + ")"
            nutzer += " - er ist nie der Korrespondent."
        else:
            nutzer = ("Der Nutzer ist der Besitzer dieser Dokumente (Empfänger fremder Post, Verfasser "
                      "eigener Schreiben) - er ist nie der Korrespondent.")
        return KORRESPONDENT_REGEL.format(nutzer=nutzer)

    def _build_owner_info(self) -> str:
        """Erstellt den Benutzer-Identitäts-Abschnitt für den Prompt."""
        try:
            from src.utils.config import get_config
            config = get_config()
            owner_name = config.get("owner_name", "")
            owner_variants = config.get("owner_name_variants", "")
            owner_company = config.get("owner_company", "")
            owner_emails = config.get("owner_emails", "")

            if not owner_name and not owner_emails:
                return ""

            names = []
            if owner_name:
                names.append(owner_name)
            if owner_variants:
                names.extend(v.strip() for v in owner_variants.split(",") if v.strip())
            if owner_company:
                names.append(owner_company)

            emails = [
                e.strip() for e in owner_emails.split(",") if e.strip()
            ] if owner_emails else []

            parts = ["\nWICHTIG - DOKUMENTBESITZER:"]
            if names:
                names_str = ", ".join(f'"{n}"' for n in names)
                parts.append(
                    f" Die folgenden Namen gehören dem Benutzer (Besitzer der Dokumente: "
                    f"Empfänger fremder Post, Verfasser eigener Schreiben): {names_str}."
                )
            if emails:
                emails_str = ", ".join(f'"{e}"' for e in emails)
                parts.append(
                    f" Die folgenden E-Mail-Adressen gehören ebenfalls dem "
                    f"Benutzer: {emails_str}."
                )
            parts.append(
                " Diese Namen und Adressen sind NICHT der Korrespondent! "
                "Der Korrespondent ist immer die GEGENPARTEI (siehe KORRESPONDENT)."
            )
            return "".join(parts)
        except Exception:
            return ""

    def _truncate_text(self, text: str, max_chars: int = None) -> str:
        """Kürzt Text auf eine maximale Länge für API-Calls."""
        if not text:
            return ""
        if max_chars is None:
            max_chars = self.config.text_limit
        if len(text) <= max_chars:
            return text
        return text[:max_chars] + "\n[... Text gekürzt ...]"

    def _check_response_text(
        self, response_text: Optional[str], finish_reason: Optional[str] = None
    ) -> Optional[str]:
        """Prueft, ob die Modellantwort ueberhaupt verwertbar ist.

        Reasoning-Modelle (z.B. GLM-5.x, DeepSeek-R1, o-Serie) verbrauchen ihr
        Token-Budget zuerst fuers "Nachdenken". Ist ``max_tokens`` zu klein,
        kommt eine leere oder abgeschnittene Antwort mit finish_reason
        ``length`` zurueck. Frueher wurde das als Erfolg ohne Vorschlag gewertet
        und still im Cache abgelegt - der Nutzer sah nie einen KI-Vorschlag.

        Returns:
            Fehlertext oder None, wenn die Antwort brauchbar aussieht.
        """
        text = (response_text or "").strip()
        truncated = str(finish_reason or "").lower() in ("length", "max_tokens")
        hint = (
            tr(
                "Token-Limit ({max_tokens}) erreicht. Bitte in den Einstellungen 'Max. "
                "Tokens' erhöhen oder ein Modell ohne Reasoning wählen."
            ).format(max_tokens=self.config.max_tokens)
        )
        if not text:
            if truncated:
                return tr("KI-Antwort leer - {hint}").format(hint=hint)
            return tr("KI-Antwort leer (Modell hat keinen Text geliefert).")
        if truncated:
            return tr("KI-Antwort abgeschnitten - {hint}").format(hint=hint)
        return None

    def _parse_json_response(
        self, response_text: str, document_text: str | None = None
    ) -> tuple[Optional[dict], Optional[str]]:
        """
        Extrahiert und parst das JSON aus einer Antwort.

        Args:
            response_text: Der rohe Text vom LLM (kann Text vor/nach dem JSON enthalten).

        Returns:
            Ein Tupel (erfolgreiches_dict, fehlermeldung). Bei Fehler ist dict None.
        """
        try:
            # Suche nach dem ersten '{' und dem letzten '}' um den JSON-Block zu finden
            match = re.search(r"(\{.*\})", response_text, re.DOTALL | re.MULTILINE)
            if not match:
                return None, "Kein gültiges JSON im Antworttext gefunden."

            json_str = match.group(1)
            data = json.loads(json_str)

            if not isinstance(data, dict):
                return None, "JSON ist kein Objekt (Dictionary)."

            # Metadaten-Schluessel vereinheitlichen (beschreibung -> description, ...)
            if "metadata" in data:
                metadata = drop_unsupported_mwst(normalize_llm_metadata(data.get("metadata")), document_text)
                metadata = fix_einheit(drop_implausible_netto(metadata, document_text), document_text)
                data["metadata"] = normalize_metadata_frist(normalize_metadata_date(metadata))

            return data, None
        except json.JSONDecodeError as e:
            return None, f"JSON Parsing Fehler: {str(e)}"
        except Exception as e:
            return None, f"Fehler beim Extrahieren von JSON: {str(e)}"

    def _parse_response(self, response_text: str, document_text: str | None = None) -> dict:
        """
        Parst die (JSON-)Antwort des LLMs in das von den Cloud-Providern
        erwartete Dictionary-Format (folder/filename/reason/confidence/metadata).

        Nutzt intern die robuste JSON-Extraktion. Schlaegt das Parsen fehl,
        wird ein leeres Default-Dict zurueckgegeben.
        """
        result = {
            "folder": None,
            "filename": None,
            "reason": None,
            "confidence": 0.0,
            "metadata": {},
        }

        data, error = self._parse_json_response(response_text, document_text)
        if error or not data:
            # Fehler mitgeben, damit Provider das als Misserfolg melden koennen
            result["error"] = error or "Keine JSON-Antwort gefunden"
            return result

        folder = data.get("folder")
        result["folder"] = folder if folder != "NULL" else None
        filename = data.get("filename")
        result["filename"] = filename if filename != "NULL" else None
        result["reason"] = data.get("reason")
        try:
            result["confidence"] = float(data.get("confidence", 0.0))
        except (TypeError, ValueError):
            result["confidence"] = 0.5
        if isinstance(data.get("metadata"), dict):
            result["metadata"] = data["metadata"]

        return result
