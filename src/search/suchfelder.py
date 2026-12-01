"""Felder direkt im Suchtext (Issue #442).

``Heizkosten steuerjahr:2025 kategorie:Nebenkosten`` - ein kleiner Uebersetzer
vor der Volltextsuche nimmt ``feld:wert`` (auch ``feld:"zwei Wörter"``) aus dem
Suchtext heraus und liefert dafuer die vorhandenen Filter von ``db.suche``.

Felder, deutsch und englisch gleichwertig, Gross-/Kleinschreibung egal:

* ``steuerjahr:`` / ``taxyear:`` - vierstellig
* ``kategorie:`` / ``category:``
* ``korrespondent:`` / ``correspondent:``
* ``schlagwort:`` / ``tag:``
* ``typ:`` / ``type:`` - pdf, mail, office, md (auch ``typ:pdf,office``, ``excel``, ``email`` ...)
* ``jahr:2024`` / ``year:`` und ``datum:2024-03`` / ``date:`` - Zeitraum (Jahr, Monat oder Tag)

Unbekannte Felder und unbrauchbare Werte (``jahr:abc``) bleiben normaler
Suchtext. Steht ein Feld mehrfach da, gilt das letzte. Was in einer
``"Wortfolge in Anfuehrungszeichen"`` steht, bleibt Suchtext. Keine Verneinung,
keine Bereiche.

Qt-frei und ohne Datenbank; die Schreibweise von Kategorie und Korrespondent
gleicht ``db.suche`` mit :func:`schreibweisen` an den Index an.
"""

from __future__ import annotations

import re
from calendar import monthrange
from typing import NamedTuple

FELDNAMEN = {
    "steuerjahr": "steuerjahr", "taxyear": "steuerjahr",
    "kategorie": "kategorie", "category": "kategorie",
    "korrespondent": "korrespondent", "correspondent": "korrespondent",
    "schlagwort": "schlagwort", "tag": "schlagwort",
    "typ": "typ", "type": "typ",
    "jahr": "zeitraum", "year": "zeitraum",
    "datum": "zeitraum", "date": "zeitraum",
}

TYPEN = ("pdf", "office", "md", "mail")
_TYP_ALIASE = {
    "excel": "office", "xlsx": "office", "xls": "office", "word": "office", "docx": "office", "doc": "office",
    "odt": "office", "e-mail": "mail", "email": "mail", "mails": "mail", "emails": "mail",
    "markdown": "md", "pdfs": "pdf",
}

# Ein Feld am Wortanfang - oder eine Wortfolge in Anfuehrungszeichen, die unangetastet bleibt
_MUSTER = re.compile(
    r'(?<![^\s(])(?P<name>' + "|".join(sorted(FELDNAMEN, key=len, reverse=True)) + r')'
    r':(?P<wert>"[^"]*"|[^\s"()]+)'
    r'|"[^"]*"',
    re.IGNORECASE,
)
_OPERATOREN = frozenset(("UND", "ODER", "NICHT", "AND", "OR", "NOT"))


class Zerlegt(NamedTuple):
    """Ergebnis von :func:`zerlege`."""

    rest: str           # Suchtext ohne die erkannten Felder
    felder: dict        # Filter fuer ``db.suche``: steuerjahr, kategorie, korrespondent, schlagwort, typ, von, bis
    stuecke: list       # die erkannten Felder, wie sie im Text standen (``['steuerjahr:2025']``)


def _zeitraum(wert: str) -> tuple[str, str] | None:
    """``2024`` | ``2024-03`` | ``2024-03-15`` | ``03.2024`` | ``15.03.2024`` -> (von, bis) als JJJJ-MM-TT."""
    m = (re.fullmatch(r"(?P<j>\d{4})(?:-(?P<m>\d{1,2})(?:-(?P<t>\d{1,2}))?)?", wert)
         or re.fullmatch(r"(?:(?P<t>\d{1,2})\.)?(?P<m>\d{1,2})\.(?P<j>\d{4})", wert))
    if not m:
        return None
    jahr = int(m["j"])
    monat = int(m["m"]) if m["m"] else None
    tag = int(m["t"]) if m["t"] else None
    if jahr < 1 or (monat is not None and not 1 <= monat <= 12):
        return None
    if monat is None:
        return f"{jahr:04d}-01-01", f"{jahr:04d}-12-31"
    letzter = monthrange(jahr, monat)[1]
    if tag is None:
        return f"{jahr:04d}-{monat:02d}-01", f"{jahr:04d}-{monat:02d}-{letzter:02d}"
    if not 1 <= tag <= letzter:
        return None
    return (f"{jahr:04d}-{monat:02d}-{tag:02d}",) * 2


def _filter(feld: str, wert: str) -> dict | None:
    """Filter zu einem Feld; ``None``, wenn der Wert nicht taugt (dann bleibt das Stueck Suchtext)."""
    wert = wert.strip().strip('"').strip()
    if not wert:
        return None
    if feld == "steuerjahr":
        return {"steuerjahr": wert} if re.fullmatch(r"\d{4}", wert) else None
    if feld == "typ":
        typen = [_TYP_ALIASE.get(t.strip().lower(), t.strip().lower()) for t in wert.split(",") if t.strip()]
        if not typen or any(t not in TYPEN for t in typen):
            return None
        return {"typ": ",".join(dict.fromkeys(typen))}
    if feld == "zeitraum":
        spanne = _zeitraum(wert)
        return {"von": spanne[0], "bis": spanne[1]} if spanne else None
    return {feld: wert}


def zerlege(text: str, nur=None) -> Zerlegt:
    """Felder aus dem Suchtext herausnehmen.

    Args:
        text: Suchtext, wie ihn der Anwender tippt.
        nur: Nur diese Felder (``{"steuerjahr", "korrespondent"}``; Zeitraum:
            ``"zeitraum"``) herausnehmen, alle anderen bleiben im Text stehen.
            ``None`` = alle.

    Returns:
        :class:`Zerlegt`. Ohne erkanntes Feld ist ``rest`` der unveraenderte Text.
    """
    text = text or ""
    felder: dict = {}
    stuecke: list[str] = []

    def ersetze(m: re.Match) -> str:
        if not m["name"]:
            return m[0]  # Wortfolge in Anfuehrungszeichen
        feld = FELDNAMEN[m["name"].lower()]
        if nur is not None and feld not in nur:
            return m[0]
        gefunden = _filter(feld, m["wert"])
        if gefunden is None:
            return m[0]
        felder.update(gefunden)
        stuecke.append(m[0])
        return " "

    rest = _MUSTER.sub(ersetze, text)
    if not stuecke:
        return Zerlegt(text, {}, [])
    # "Heizkosten UND steuerjahr:2025" -> "Heizkosten": uebrig gebliebene Operatoren am Rand entfernen
    woerter = rest.split()
    while woerter and woerter[-1] in _OPERATOREN:
        woerter.pop()
    while woerter and woerter[0] in _OPERATOREN - {"NICHT", "NOT"}:
        woerter.pop(0)
    return Zerlegt(" ".join(woerter), felder, stuecke)


def schreibweisen(wert: str, bekannte) -> list[str]:
    """Im Index vorkommende Schreibweisen zu einem getippten Wert.

    ``rechnung`` -> ``["Rechnung"]`` (Gross-/Kleinschreibung egal); gibt es den
    Wert nicht genau, alle Werte, die ihn enthalten (``stadtwerke`` ->
    ``["Stadtwerke Musterstadt"]``). Ohne Entsprechung ``[wert]``.
    """
    gesucht = wert.casefold()
    bekannte = [b for b in bekannte if b]
    genau = [b for b in bekannte if b.casefold() == gesucht]
    if genau:
        return genau
    enthalten = [b for b in bekannte if gesucht in b.casefold()]
    return enthalten[:200] or [wert]
