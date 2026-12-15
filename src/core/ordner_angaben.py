"""
Angaben aus Ordnernamen lesen und an die Dokumente schreiben (Issue #611). Ohne Qt.

Wer seine Ablage von Hand sortiert hat ("Steuer 2025/Handwerker_Meyer/scan001.pdf"), bekommt
daraus Steuerjahr und Kategorie oder Korrespondent:

- Steuerjahr: die Jahreszahl im Namen des Ordners oder des naechsten Ordners darueber.
- Korrespondent: wenn der Ordnername oder ein Teil davon ein schon bekannter Korrespondent ist.
- Kategorie: sonst der ganze Ordnername (ohne das Steuerjahr, das schon eine eigene Angabe ist).

:func:`erkennen` liefert je Ordner mit PDFs eine :class:`Zeile` fuer die Uebersicht,
:func:`uebernehmen` fuellt danach nur leere Felder, :func:`zuruecknehmen` ist Strg+Z.
Geschrieben wird ueber :mod:`src.core.feld_fuer_alle`.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Mapping, Optional

from src.core import feld_fuer_alle as kern
from src.core.duplikate import dateien_unter
from src.core.erechnung import ist_erechnung
from src.core.feld_fuer_alle import KATEGORIE, KORRESPONDENT, STEUERJAHR
from src.core.ki_sprache import ALLE_KATEGORIEN_KLEIN
from src.core.korrespondenten import _zielkarte, auffaelligkeit, schluessel
from src.core.ordner_vorschlaege import ziel_jahr
from src.core.pdf_metadata import ist_pdf
from src.core.similar_documents import _YEAR_RE

HINWEIS_AB = 2000  # ab so vielen PDFs sagt die Uebersicht, dass es dauert
_TAKT_S = 0.1  # hoechstens so oft Fortschritt melden

# Ordner, die ausser dem Jahr nichts sagen ("Steuerjahr 2025")
_NUR_JAHR = frozenset({"jahr", "steuerjahr", "year", "tax year"})


@dataclass
class Zeile:
    """Vorschlag fuer alle PDFs, die direkt in ``ordner`` liegen."""

    ordner: Path
    anzeige: str  # Pfad ab dem gewaehlten Ordner
    pdfs: list[Path]
    jahr: str = ""
    art: str = KATEGORIE  # KATEGORIE oder KORRESPONDENT
    namen: dict[str, str] = field(default_factory=dict)  # Vorschlag je Art (zum Umstellen)


# --------------------------------------------------------------------------- Erkennen

def bekannte_korrespondenten(eintraege: Iterable[Mapping], namen: Iterable[str],
                             owner: Iterable[str] = ()) -> dict[str, str]:
    """Vergleichswert -> Schreibweise aller bekannten Korrespondenten.

    ``eintraege``: Zeilen der Korrespondenten-Verwaltung (mit Aliassen), sie gehen vor;
    ``namen``: gelernte und im Suchindex vorkommende. Ohne den Nutzer selbst und Formularverlage.
    """
    karte = _zielkarte(eintraege)
    for name in namen:
        name = str(name or "").strip()
        k = schluessel(name)
        if k:
            karte.setdefault(k, name)
    owner = list(owner)
    return {k: name for k, name in karte.items() if k and auffaelligkeit(name, owner) is None}


def korrespondent_im_namen(name: str, bekannte: Mapping[str, str]) -> Optional[str]:
    """Bekannter Korrespondent, der ``name`` ist oder als ganze Woerter darin steht (der laengste)."""
    woerter = schluessel(name).split()
    for laenge in range(len(woerter), 0, -1):
        for i in range(len(woerter) - laenge + 1):
            teil = " ".join(woerter[i:i + laenge])
            if teil not in bekannte or teil in ALLE_KATEGORIEN_KLEIN:
                continue
            # Kuerzel und Zahlen nur, wenn der Ordner genau so heisst
            if laenge == len(woerter) or (len(teil) >= 3 and re.search(r"[^\W\d]", teil)):
                return bekannte[teil]
    return None


def jahr_aus_pfad(ordner: Path) -> str:
    """Steuerjahr aus dem Ordnernamen oder dem naechsten Ordner darueber; "" ohne eindeutiges Jahr."""
    for teil in reversed(Path(ordner).parts[1:]):
        jahre = set(_YEAR_RE.findall(teil))
        if len(jahre) > 1:
            return ""  # "Nebenkosten 2024-2025": nicht raten
        if jahre:
            break
    jahr = ziel_jahr(ordner, [])  # ohne Dateien: nur aus dem Pfad
    return str(jahr) if jahr else ""


def _name_ohne_jahr(name: str) -> str:
    """Ordnername ohne seine (eine) Jahreszahl; "" , wenn dann nichts Aussagekraeftiges bleibt."""
    if len(set(_YEAR_RE.findall(name))) == 1:
        name = " ".join(_YEAR_RE.sub(" ", name).split()).strip(" _-.,()[]")
    if not re.search(r"[^\W\d_]", name) or name.casefold() in _NUR_JAHR:
        return ""
    return name


def _sprechender_name(ordner: Path, wurzel: Path) -> str:
    """Name von ``ordner``; sagt er nur ein Jahr ("Strom/2025"), der des Ordners darueber (unterhalb der Wurzel)."""
    name = _name_ohne_jahr(ordner.name)
    while not name and ordner != wurzel and ordner.parent != wurzel and ordner.parent != ordner:
        ordner = ordner.parent
        name = _name_ohne_jahr(ordner.name)
    return name


def zeile_fuer(ordner: Path, wurzel: Path, pdfs: list[Path], bekannte: Mapping[str, str]) -> Zeile:
    """Vorschlag fuer einen Ordner aus seinem Namen und den Namen darueber."""
    name = _sprechender_name(ordner, wurzel)
    korrespondent = korrespondent_im_namen(name, bekannte) if name else None
    try:
        anzeige = str(ordner.relative_to(wurzel.parent)) if wurzel.name else str(ordner)
    except ValueError:
        anzeige = str(ordner)
    return Zeile(
        ordner=ordner, anzeige=anzeige, pdfs=pdfs, jahr=jahr_aus_pfad(ordner),
        art=KORRESPONDENT if korrespondent else KATEGORIE,
        namen={KATEGORIE: kern.wert_saeubern(KATEGORIE, name),
               KORRESPONDENT: korrespondent or " ".join(name.replace("_", " ").split())},
    )


def erkennen(wurzel: Path, bekannte: Mapping[str, str],
             abbruch: Optional[Callable[[], bool]] = None) -> Optional[list[Zeile]]:
    """Je Ordner unter ``wurzel`` (auch sie selbst) mit PDFs eine Zeile; None bei Abbruch."""
    wurzel = Path(wurzel)
    je_ordner: dict[Path, list[Path]] = {}
    for datei in dateien_unter(wurzel, abbruch):
        if ist_pdf(datei) and not datei.name.startswith("."):
            je_ordner.setdefault(datei.parent, []).append(datei)
    if abbruch is not None and abbruch():
        return None
    return [zeile_fuer(ordner, wurzel, sorted(je_ordner[ordner]), bekannte)
            for ordner in sorted(je_ordner, key=lambda o: [t.casefold() for t in o.parts])]


# --------------------------------------------------------------------------- Schreiben

@dataclass
class Bilanz:
    """Ausgang von :func:`uebernehmen` bzw. :func:`zuruecknehmen`."""

    geaendert: list[tuple[Path, dict]] = field(default_factory=list)  # (PDF, Felder)
    unveraendert: int = 0
    fehler: list[tuple[Path, dict]] = field(default_factory=list)
    offen: list[tuple[Path, dict]] = field(default_factory=list)  # nach "Abbrechen" nicht mehr angefasst
    index_felder: dict[Path, dict] = field(default_factory=dict)  # gemeldet, fuer Panel und Trefferkarten


def _durchlaufen(auftraege, aktion: Callable, melden: Callable[[Path, dict, bool], bool],
                 fortschritt: Optional[Callable], abbruch: Optional[Callable[[], bool]],
                 warten: Optional[Callable[[float], bool]]) -> Bilanz:
    bilanz = Bilanz()
    auftraege = list(auftraege)
    # Der Suchindex arbeitet fruehere Meldungen noch ab: erst danach ist "leer" wirklich leer
    while warten is not None and not warten(0.5):
        if abbruch is not None and abbruch():
            bilanz.offen = auftraege
            return bilanz
    zuletzt = 0.0
    for i, (pfad, werte) in enumerate(auftraege):
        if abbruch is not None and abbruch():
            bilanz.offen = auftraege[i:]
            break
        jetzt = time.monotonic()
        if fortschritt is not None and jetzt - zuletzt >= _TAKT_S:
            zuletzt = jetzt
            fortschritt(i, len(auftraege), pfad.name)
        try:
            erg = aktion(pfad, werte)
            status = erg.status
            if status == "gesetzt":
                # Bei einer E-Rechnung ist der Suchindex der einzige Ort der Angaben: gleich
                # schreiben und pruefen. Sonst genuegt die Warteschlange, die Datei traegt sie.
                nur_index = ist_erechnung(pfad)
                if not melden(pfad, erg.index_felder, nur_index) and nur_index:
                    status = "fehler"
        except Exception as e:  # noqa: BLE001 - eine Datei darf den Rest (und Strg+Z) nicht verhindern
            print(f"Angaben aus Ordnernamen ({pfad.name}): {e}")
            status = "fehler"
        if status == "gesetzt":
            felder = {k: v for k, v in erg.index_felder.items() if k != "_leeren"}
            bilanz.geaendert.append((pfad, felder or werte))
            bilanz.index_felder[pfad] = erg.index_felder
        elif status == "unveraendert":
            bilanz.unveraendert += 1
        else:
            bilanz.fehler.append((pfad, werte))
    return bilanz


def uebernehmen(auftraege, melden, fortschritt=None, abbruch=None, warten=None) -> Bilanz:
    """``auftraege``: (PDF, {Feld: Wert}); fuellt nur leere Felder.

    ``melden(pfad, index_felder, sofort)`` traegt in den Suchindex ein, ``warten(sekunden)``
    meldet True, sobald dessen Warteschlange leer ist. ``geaendert`` nennt je PDF die
    wirklich gefuellten Felder - genau die nimmt :func:`zuruecknehmen` wieder weg.
    """
    return _durchlaufen(auftraege, kern.leere_fuellen, melden, fortschritt, abbruch, warten)


def zuruecknehmen(aenderungen, melden, fortschritt=None, abbruch=None, warten=None) -> Bilanz:
    """Strg+Z: die von :func:`uebernehmen` gefuellten Felder wieder leeren."""
    return _durchlaufen(aenderungen, kern.gefuellte_leeren, melden, fortschritt, abbruch, warten)


def kurzname(pfad: Path, wurzel: Path) -> str:
    """Pfad ab dem gewaehlten Ordner fuer Meldungen (``scan001.pdf`` gibt es oft mehrfach)."""
    try:
        return os.path.join(wurzel.name, str(Path(pfad).relative_to(wurzel)))
    except ValueError:
        return str(pfad)
