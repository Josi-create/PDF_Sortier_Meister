"""
E-Rechnungen erkennen und lesen (Issues #601, #606) - Qt-frei.

Eine ZUGFeRD- oder Factur-X-Rechnung ist eine PDF (meist PDF/A-3), in der die
Rechnungsdaten zusaetzlich als XML-Datei stecken (``factur-x.xml``,
``zugferd-invoice.xml``, ``ZUGFeRD-invoice.xml`` oder ``xrechnung.xml``).
Rechtlich massgeblich sind die Daten im XML. Solche Dateien muessen so
aufbewahrt werden, wie sie angekommen sind; das Programm benennt sie deshalb
nur um und verschiebt sie. Seine Angaben (Kategorie, Steuerjahr ...) stehen
dann nur im Suchindex, nicht in der Datei (``pdf_metadata.write_metadata``).
Seiten bearbeiten, Drehen, Zusammenfuegen und Trennen sind gesperrt
(``ErechnungGeschuetzt``).

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Optional

from src.i18n import tr

# Namen der eingebetteten Rechnung, klein geschrieben (ZUGFeRD 1.0, 2.0, 2.1/Factur-X, XRechnung-Profil)
ANLAGE_NAMEN = ("factur-x.xml", "zugferd-invoice.xml", "xrechnung.xml")

MAX_XML_BYTES = 20 * 1024 * 1024  # groessere "Rechnungen" werden nicht gelesen


class ErechnungGeschuetzt(Exception):
    """Die Aktion wuerde eine E-Rechnung veraendern."""


def sperrtext() -> str:
    """Begruendung fuer gesperrte Aktionen (Meldung und Tooltip)."""
    return tr("Die PDF ist eine E-Rechnung (ZUGFeRD/Factur-X) und bleibt unverändert: Die Rechnungsdaten "
              "stecken als XML in der Datei und gingen beim Bearbeiten, Drehen, Zusammenfügen oder Trennen "
              "verloren. E-Rechnungen müssen so aufbewahrt werden, wie sie angekommen sind.")


def _passt(name) -> bool:
    return bool(name) and os.path.basename(str(name)).strip().lower() in ANLAGE_NAMEN


# ---------------------------------------------------------------------------------------------- Erkennen

def anlage_pikepdf(pdf) -> Optional[str]:
    """Name der eingebetteten Rechnung einer mit pikepdf geoeffneten PDF, sonst None."""
    try:
        for schluessel, spec in pdf.attachments.items():
            if _passt(schluessel):
                return str(schluessel)
            try:
                if _passt(spec.filename):
                    return str(spec.filename)
            except Exception:  # noqa: BLE001 - kaputte Dateiangabe: naechste
                pass
    except Exception:  # noqa: BLE001 - ohne lesbare Anlagen keine E-Rechnung
        return None
    return None


def anlage_pymupdf(doc) -> Optional[str]:
    """Name der eingebetteten Rechnung einer mit PyMuPDF geoeffneten PDF, sonst None."""
    try:
        namen = doc.embfile_names()
    except Exception:  # noqa: BLE001
        return None
    for name in namen:
        if _passt(name):
            return name
        try:
            info = doc.embfile_info(name)
        except Exception:  # noqa: BLE001
            continue
        if _passt(info.get("ufilename")) or _passt(info.get("filename")):
            return name
    return None


_cache: dict[tuple, Optional[str]] = {}
_cache_sperre = threading.Lock()
_CACHE_HOECHSTENS = 4096


def anlage_name(pfad: Path | str) -> Optional[str]:
    """Name der eingebetteten Rechnung, wenn ``pfad`` eine E-Rechnung ist, sonst None.

    Nur fuer Dateien auf ``.pdf``; das Ergebnis wird je Pfad, Groesse und
    Aenderungszeit gemerkt (Kacheln fragen oft).
    """
    pfad = Path(pfad)
    if pfad.suffix.lower() != ".pdf":
        return None
    try:
        st = pfad.stat()
    except OSError:
        return None
    schluessel = (os.path.normcase(str(pfad)), st.st_size, st.st_mtime_ns)
    with _cache_sperre:
        if schluessel in _cache:
            return _cache[schluessel]
    name = None
    try:
        import pymupdf

        with pymupdf.open(str(pfad)) as doc:
            if not doc.needs_pass:
                name = anlage_pymupdf(doc)
    except Exception:  # noqa: BLE001 - unlesbar: keine E-Rechnung
        name = None
    with _cache_sperre:
        if len(_cache) >= _CACHE_HOECHSTENS:
            _cache.clear()
        _cache[schluessel] = name
    return name


def ist_erechnung(pfad: Path | str) -> bool:
    """True, wenn ``pfad`` eine PDF mit eingebetteter Rechnung (ZUGFeRD, Factur-X, XRechnung) ist."""
    return anlage_name(pfad) is not None


def rechnung_xml(pfad: Path | str) -> Optional[bytes]:
    """Die eingebettete Rechnung als Bytes (unveraendert), sonst None."""
    try:
        import pymupdf

        with pymupdf.open(str(pfad)) as doc:
            if doc.needs_pass:
                return None
            name = anlage_pymupdf(doc)
            if name is None:
                return None
            if doc.embfile_info(name).get("length", 0) > MAX_XML_BYTES:
                return None
            return doc.embfile_get(name)
    except Exception:  # noqa: BLE001
        return None


def pruefen_veraenderbar(pfade) -> None:
    """``ErechnungGeschuetzt``, wenn einer der Pfade eine E-Rechnung ist."""
    for pfad in pfade:
        if ist_erechnung(pfad):
            raise ErechnungGeschuetzt(sperrtext())
