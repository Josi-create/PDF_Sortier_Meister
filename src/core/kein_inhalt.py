"""Dokumente ohne lesbaren Text und KI-Antworten ohne Inhalt erkennen (Issue #632).

Ein Foto ohne Textebene oder eine fast leere Seite gibt der KI nichts zu lesen.
Frueher fragte das Programm sie trotzdem, und ihr Hinweis ("Kein Dokumentinhalt
vorhanden; Dokument kann nicht ...") wurde zum Dateinamen. Hier steht beides:
wann die KI gar nicht erst gefragt wird, und woran eine Antwort zu erkennen ist,
die nur sagt, dass nichts zu lesen war.

GPL-3.0-or-later - Copyright (c) 2026
"""
from __future__ import annotations

import re
import unicodedata

# Weniger Buchstaben/Ziffern als das: kein lesbarer Text. Ein Bild ohne Textebene liefert
# "", eine leere Seite hoechstens Satzzeichen. Bewusst niedrig: Auch drei Woerter auf einem
# Umschlag duerfen an die KI gehen - meldet sie dann nur "nicht lesbar", faengt das
# ist_kein_inhalt_antwort ab.
MIN_ZEICHEN = 1

# Was eine KI schreibt, wenn sie nichts lesen konnte (klein, ohne Umlaute,
# Trennzeichen als Leerzeichen; siehe _vereinfachen)
_HINWEISE = (
    "kein dokumentinhalt",
    "keinen dokumentinhalt",
    "kein inhalt",
    "keinen inhalt",
    "kein lesbarer",
    "keinen lesbaren",
    "kein text vorhanden",
    "kein text erkannt",
    "kein text gefunden",
    "keinen text",
    "nicht lesbar",
    "unlesbar",
    "nicht analysiert werden",
    "nicht inhaltlich analysiert",
    "leeres dokument",
    "dokument ist leer",
    "no content",
    "no document content",
    "no readable",
    "no text",
    "not readable",
    "unreadable",
    "cannot be analyzed",
    "could not be analyzed",
    "empty document",
)
# Anfaenge eines Satzes, mit dem die KI statt eines Namens antwortet
_SATZANFAENGE = (
    "das dokument ist nicht",
    "das dokument enthaelt kein",
    "dokument enthaelt kein",
    "the document is not",
    "the document contains no",
)


def _vereinfachen(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").lower()
    for alt, neu in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(alt, neu)
    text = re.sub(r"\.pdf$", "", text)
    text = re.sub(r"[\s_\-;:,.]+", " ", text)
    return text.strip()


def hat_lesbaren_text(text: str | None) -> bool:
    """True, wenn der Text genug Buchstaben oder Ziffern hat, um die KI zu fragen."""
    zaehler = 0
    for zeichen in text or "":
        if zeichen.isalnum():
            zaehler += 1
            if zaehler >= MIN_ZEICHEN:
                return True
    return False


def ist_kein_inhalt_antwort(dateiname: str | None, beschreibung: str | None = None) -> bool:
    """True, wenn der Namensvorschlag der KI nur meldet, dass nichts zu lesen war.

    Der Name zaehlt, wenn er einen der Hinweise enthaelt oder mit einem solchen Satz
    beginnt ("Das-Dokument-ist-nicht"). Die Zusammenfassung zaehlt nur, wenn sie kurz
    ist und selbst so ein Hinweis ist - eine echte Zusammenfassung kann "nicht lesbar"
    durchaus erwaehnen.
    """
    name = _vereinfachen(dateiname or "")
    # Datum und Kategorie vorne ("2026-12-16_Sonstiges_Kein-Dokumentinhalt") nicht mitzaehlen
    if any(h in name for h in _HINWEISE):
        return True
    ohne_kopf = re.sub(r"^(\d{4} \d{2} \d{2} |\d{8} )?((sonstiges|other|unbekannt|unknown) )?", "", name)
    if any(ohne_kopf.startswith(s) for s in _SATZANFAENGE):
        return True
    text = _vereinfachen(beschreibung or "")
    if text and len(text) <= 160:
        return any(text.startswith(s) for s in _SATZANFAENGE) or any(
            text.startswith(h) for h in _HINWEISE)
    return False
