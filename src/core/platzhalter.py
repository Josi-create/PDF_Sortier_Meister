"""Platzhalter fuer "nicht vorhanden" in KI-Antworten erkennen (Issue #567).

Modelle schreiben in Felder ohne Wert gern ``UNBEKANNT``, ``n/a`` oder ``null``,
kleinere Modelle auch verschrieben (``UNBEKNANT``, ``Unbek.``, ``unkown``).
Solche Werte gelten als leer. Ein echter Wert, der das Wort nur enthaelt
(``Unbekannt GmbH``), bleibt erhalten.
"""

from __future__ import annotations

import re

# Vergleichsform ohne Satzzeichen; "n/a", "n.a." -> "na", "k.a." -> "ka", "-" / "?" -> ""
_PLATZHALTER = {
    "unbekannt", "unknown", "unkown", "na", "keine angabe", "keine angaben",
    "none", "null", "nil",
}
# "KA" ohne Punkte kann ein echter Wert sein (Kfz-Kennzeichen), nur mit Punkt ein Platzhalter
_PLATZHALTER_MIT_PUNKT = {"k.a.", "k. a.", "k.a"}
# Ein einzelnes Wort mit diesem Anfang: UNBEKNANT, UNBEKNUNNT, Unbek., unbekant, unkonwn ...
_WORTANFAENGE = ("unbek", "unkn", "unkow")
_SATZZEICHEN_RE = re.compile(r"[^\w\s]")


def ist_platzhalter(wert) -> bool:
    """True, wenn ``wert`` leer ist oder nur aus einem Platzhalter fuer "unbekannt" besteht."""
    if wert is None:
        return True
    text = " ".join(str(wert).split()).casefold()
    if text in _PLATZHALTER_MIT_PUNKT:
        return True
    kern = " ".join(_SATZZEICHEN_RE.sub("", text).split())
    if not kern or kern in _PLATZHALTER:
        return True
    return " " not in kern and kern.isalpha() and kern.startswith(_WORTANFAENGE)
