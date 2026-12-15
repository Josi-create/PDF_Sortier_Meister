"""
Ein Feld fuer viele Dokumente auf einmal setzen (Issue #602).

Felder: Steuerjahr, Kategorie, Schlagwort (wird hinzugefuegt, vorhandene
bleiben) und Standort des Papier-Originals (Issue #593). Datum, Betrag und
Korrespondent gehoeren nicht dazu: Sie sind je Dokument verschieden.

:func:`setzen` schreibt den Wert in eine PDF und liefert den alten Wert;
:func:`zuruecksetzen` stellt ihn fuer Strg+Z wieder her (auch "kein Wert").
Beide liefern ausserdem die Felder fuer den Suchindex. Ohne Qt.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from src.core import schlagwoerter as schlagwort_regeln
from src.core import standort_original
from src.core.metadata_choices import clean_category
from src.core.pdf_metadata import PDFMetadata, ist_pdf, read_metadata, write_metadata

STEUERJAHR = "steuerjahr"
KATEGORIE = "kategorie"
SCHLAGWORT = "schlagwort"
STANDORT = "standort"
FELDER = (STEUERJAHR, KATEGORIE, SCHLAGWORT, STANDORT)

# Spalte im Suchindex je Feld
INDEX_FELD = {STEUERJAHR: "steuerjahr", KATEGORIE: "kategorie", SCHLAGWORT: "schlagwoerter", STANDORT: "standort"}

_JAHR_RE = re.compile(r"(19|20)\d{2}")


@dataclass
class Ergebnis:
    """Ausgang fuer eine Datei: ``status`` ist "gesetzt", "unveraendert" oder "fehler"."""
    status: str
    alt: Optional[str] = None
    index_felder: dict = field(default_factory=dict)


def wert_saeubern(feld: str, wert) -> str:
    """Eingabe des Nutzers in der Form, die in die PDF kommt ("" = ungueltig/leer)."""
    text = " ".join(str(wert or "").split())
    if feld == STEUERJAHR:
        return text if _JAHR_RE.fullmatch(text) else ""
    if feld == KATEGORIE:
        return clean_category(text)
    if feld == SCHLAGWORT:
        return schlagwort_regeln.als_text(schlagwort_regeln.aus_eingabe(text))
    if feld == STANDORT:
        return standort_original.saeubern(text)
    raise ValueError(f"Unbekanntes Feld: {feld}")


def _wert_in(meta: Optional[PDFMetadata], feld: str) -> Optional[str]:
    if meta is None:
        return None
    wert = {STEUERJAHR: meta.steuerjahr, KATEGORIE: meta.subject,
            SCHLAGWORT: meta.schlagwoerter, STANDORT: meta.standort}[feld]
    wert = str(wert).strip() if wert is not None else ""
    return wert or None


def setzen(pfad: Path, feld: str, wert: str) -> Ergebnis:
    """``wert`` (schon gesaeubert) in die PDF schreiben; beim Schlagwort hinzufuegen."""
    pfad = Path(pfad)
    if not ist_pdf(pfad) or not wert:
        return Ergebnis("fehler")
    meta = read_metadata(pfad)
    if meta is None:
        return Ergebnis("fehler")  # nicht lesbar (beschaedigt, Passwort, gesperrt)
    from src.core import erechnung
    if erechnung.ist_erechnung(pfad):
        # Issue #613: Die Angaben einer E-Rechnung stehen nur im Suchindex. Der Wert von
        # vorher (fuer "hatte den Wert schon" und Strg+Z) kommt deshalb von dort.
        meta = erechnung.metadaten_lesen(pfad, index_eintrag=lambda p: erechnung._index_eintrag(p))[0] or meta
    alt = _wert_in(meta, feld)
    if feld == SCHLAGWORT:
        vorhanden = schlagwort_regeln.aus_eingabe(alt or "")
        bekannt = {w.casefold() for w in vorhanden}
        neu = vorhanden + [w for w in schlagwort_regeln.aus_eingabe(wert) if w.casefold() not in bekannt]
        if len(neu) == len(vorhanden):
            return Ergebnis("unveraendert", alt)
        daten = PDFMetadata(schlagwoerter=schlagwort_regeln.als_text(neu))
    else:
        if alt == wert:
            return Ergebnis("unveraendert", alt)
        daten = {STEUERJAHR: PDFMetadata(steuerjahr=wert), KATEGORIE: PDFMetadata(subject=wert),
                 STANDORT: PDFMetadata(standort=wert)}[feld]
    if not write_metadata(pfad, daten):
        return Ergebnis("fehler", alt)
    return Ergebnis("gesetzt", alt, _index_felder(feld, daten, wert))


def zuruecksetzen(pfad: Path, feld: str, alt: Optional[str]) -> Ergebnis:
    """Den Wert von vor :func:`setzen` wiederherstellen; ``alt`` None entfernt das Feld."""
    pfad = Path(pfad)
    if not ist_pdf(pfad) or not pfad.is_file():
        return Ergebnis("fehler", alt)
    if feld == SCHLAGWORT:
        daten = PDFMetadata(schlagwoerter=alt or "")
    elif feld == STANDORT:
        daten = PDFMetadata(standort=alt or "")
    elif alt:
        daten = PDFMetadata(steuerjahr=alt) if feld == STEUERJAHR else PDFMetadata(subject=alt)
    else:
        if not _entfernen(pfad, feld):
            return Ergebnis("fehler", alt)
        return Ergebnis("gesetzt", alt, index_felder(feld, ""))
    if not write_metadata(pfad, daten):
        return Ergebnis("fehler", alt)
    return Ergebnis("gesetzt", alt, _index_felder(feld, daten, alt or ""))


def _index_felder(feld: str, daten: PDFMetadata, wert: str) -> dict:
    if feld == SCHLAGWORT:
        # write_metadata hat den Gesamtwert von pdf:Keywords eingetragen
        return index_felder(feld, daten.keywords or "")
    return index_felder(feld, wert)


def index_felder(feld: str, wert: str) -> dict:
    """Meldung an den Suchindex; ein leerer Wert loescht die Spalte ausdruecklich (``_leeren``)."""
    spalte = INDEX_FELD[feld]
    return {spalte: wert} if wert else {"_leeren": (spalte,)}


def _entfernen(pfad: Path, feld: str) -> bool:
    """Steuerjahr (Info-Dictionary) oder Kategorie (``dc:subject``) aus der PDF loeschen.

    ``write_metadata`` laesst leere Werte stehen, wie sie sind; Strg+Z muss ein
    vorher fehlendes Feld aber wieder entfernen. E-Rechnungen (Issue #601) bleiben
    unveraendert: ``setzen`` hat dort nichts in die Datei geschrieben, also gibt es
    auch nichts zu entfernen.
    """
    from src.core.erechnung import ist_erechnung
    if ist_erechnung(pfad):
        return True
    try:
        import pikepdf

        with pikepdf.open(pfad, allow_overwriting_input=True) as pdf:
            if feld == STEUERJAHR:
                if pdf.docinfo is not None and "/Steuerjahr" in pdf.docinfo:
                    del pdf.docinfo["/Steuerjahr"]
            else:
                with pdf.open_metadata() as meta:
                    if "dc:subject" in meta:
                        del meta["dc:subject"]
            pdf.save()
        return True
    except Exception as e:  # noqa: BLE001 - je Datei melden
        print(f"Feld nicht entfernt ({pfad.name}): {e}")
        return False
