"""Auswahllisten fuer Metadaten-Felder im Detail-Panel (Issue #110)."""
from __future__ import annotations

import re
from typing import Iterable

from src.core import ki_sprache

# Kategorien aus dem KI-Antwortschema - Rueckfall, solange die eigene
# Sammlung noch keine 10 verschiedenen Kategorien hergibt. Die deutsche
# Fassung; die Aufklappliste nimmt die der KI-Sprache (Issue #454).
DEFAULT_CATEGORIES: tuple[str, ...] = ki_sprache.KATEGORIEN[ki_sprache.DEUTSCH]


RECENT_CATEGORIES_KEY = "recent_categories"
RECENT_CATEGORIES_MAX = 15
# Aus dem Suchindex nur "echte" Kategorien: alte KI-Ausrutscher wie
# "Nebenkosten Schmutzwassergebuehr" sind lang und mehrwortig
MAX_INDEX_CATEGORY_LEN = 20
MAX_INDEX_CATEGORY_WORDS = 2


def remember_category(recent: Iterable[str] | None, category: str) -> list[str]:
    """Kategorie nach vorn in die Zuletzt-verwendet-Liste (max. RECENT_CATEGORIES_MAX)."""
    category = (category or "").strip()
    result = [c for c in (recent or []) if isinstance(c, str) and c.strip()]
    if not category:
        return result
    result = [c for c in result if c.strip().lower() != category.lower()]
    return ([category] + result)[:RECENT_CATEGORIES_MAX]


# Beide Sprachfassungen: eine abgeschriebene Auswahlliste ist deutsch wie englisch keine Wahl
_DEFAULT_LOWER = set(ki_sprache.ALLE_KATEGORIEN_KLEIN)
# "{'Sonstiges'}", "['Rechnung']", "('Bank',)": Python-Darstellung einer Sammlung
_SAMMLUNG_RE = re.compile(r"^[\[{(](.*)[\]})]$", re.S)
_LEER_WERTE = {"", "none", "null", "unbekannt", "unknown", "n/a", "-"}
# Aufzaehlung mehrerer Kategorien: "Rechnung/Vertrag", "Rechnung, Vertrag", "Rechnung oder Vertrag"
_AUFZAEHLUNG_RE = re.compile(r"\s*(?:/|,|;|\||\boder\b|\bor\b|:)\s*", re.I)


def clean_category(value) -> str:
    """Genau eine Kategorie aus einem KI-, PDF- oder Datenbankwert.

    - Sammlungen (XMP-Bag als ``set``, Listen) und ihre Textform wie
      ``"{'Sonstiges'}"`` ergeben das (erste) enthaltene Element; bei mehreren
      gewinnt eine Standardkategorie.
    - Die aus dem KI-Prompt abgeschriebene Auswahlliste
      (``Rechnung/Vertrag/Steuer/...``, auch gekuerzt oder mit Komma/"oder")
      ist keine Wahl und ergibt "".
    - Platzhalter wie ``UNBEKANNT``/``null`` und Woerterbuecher ergeben "".
    """
    if value is None or isinstance(value, dict):
        return ""
    if isinstance(value, (list, tuple, set, frozenset)):
        items = sorted(value, key=str) if isinstance(value, (set, frozenset)) else list(value)
        cats = [c for c in (clean_category(i) for i in items) if c]
        known = [c for c in cats if c.lower() in _DEFAULT_LOWER]
        return (known or cats or [""])[0]
    text = " ".join(str(value).split())
    match = _SAMMLUNG_RE.match(text)
    if match:
        return clean_category([t.strip().strip("'\"") for t in match.group(1).split(",")])
    text = text.strip("'\"").strip()
    if text.lower() in _LEER_WERTE:
        return ""
    parts = [p.strip(" .:").lower() for p in _AUFZAEHLUNG_RE.split(text)]
    if len(parts) > 1 and sum(p in _DEFAULT_LOWER for p in parts) >= 2:
        return ""
    return text


def _looks_like_category(name: str) -> bool:
    return len(name) <= MAX_INDEX_CATEGORY_LEN and len(name.split()) <= MAX_INDEX_CATEGORY_WORDS


def category_choices(
    recent: Iterable[str] | None,
    top_from_db: Iterable[str] | None = None,
    limit: int = 10,
) -> list[str]:
    """Aufklappliste der Kategorie (Issue #110).

    Reihenfolge: zuletzt vom Nutzer verwendete Kategorien (neueste zuerst),
    dann die haeufigsten aus dem Suchindex (nur kurze, kategorie-artige
    Namen), dann Standardwerte in der Sprache der KI-Vorschlaege (Issue #454;
    schon vergebene deutsche Kategorien bleiben daneben stehen). Doppelte (Gross-/Kleinschreibung egal)
    erscheinen einmal.
    """
    candidates = list(recent or [])
    candidates += [n for n in (top_from_db or []) if n and _looks_like_category(n.strip())]
    candidates += list(ki_sprache.kategorien())
    result: list[str] = []
    seen: set[str] = set()
    for name in candidates:
        name = (name or "").strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        result.append(name)
        if len(result) >= limit:
            break
    return result


_YEAR_RE = re.compile(r"(?<!\d)(19|20)\d{2}(?!\d)")
_CURRENCY_RE = re.compile(r"(?i)\s*(€|eur|euro|\$|usd|chf)\s*")


def normalize_for_field(field_key: str, text: str) -> str:
    """Markierten Text fuer ein Metadaten-Feld aufbereiten (Issue #109).

    Leerraum wird immer zusammengefasst; je nach Feld faellt Beiwerk weg:
    IBAN ohne Leerzeichen, Betraege ohne Waehrungszeichen, MwSt ohne "%",
    Steuerjahr als vierstellige Jahreszahl, Datum als JJJJ-MM-TT (Issue #132;
    unlesbares bleibt stehen, damit das Feld die Eingabe zeigt).
    """
    text = " ".join((text or "").split())
    if field_key == "buchungsdatum":
        from src.core.document_date import parse_user_date
        return parse_user_date(text) or text
    if field_key == "iban":
        return text.replace(" ", "").upper()
    if field_key in ("betrag_netto", "betrag_brutto"):
        return _CURRENCY_RE.sub(" ", text).strip(" :")
    if field_key == "mwst_satz":
        return text.replace("%", "").strip(" :")
    if field_key == "steuerjahr":
        match = _YEAR_RE.search(text)
        return match.group(0) if match else text
    if field_key == "waehrung":
        return text.upper().replace("€", "EUR")
    return text

