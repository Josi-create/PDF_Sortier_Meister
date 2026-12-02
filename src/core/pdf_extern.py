"""
"PDF bearbeiten": eine PDF in LibreOffice Draw aendern und zurueckholen (Issue #335) - Qt-frei.

Seiten loeschen, drehen und umsortieren kann das Programm selbst
(``pdf_seiten``). Fuer Aenderungen **auf** einer Seite (Text aendern,
schwaerzen, etwas einfuegen) wird LibreOffice Draw gestartet.

Ablauf
------
LibreOffice bekommt nicht das Original, sondern eine **Arbeitskopie** in einem
eigenen Ordner der Programmdaten. Das hat drei Gruende: Das Original bleibt
unberuehrt, bis der Anwender wirklich speichert; LibreOffice haelt keine Sperre
auf der Datei im Scan- oder Zielordner (dort schreibt das Programm selbst
Metadaten); und eine Aenderung an der Arbeitskopie kann nur aus LibreOffice
kommen, sie ist also eindeutig zu erkennen.

Speichert der Anwender in LibreOffice ("Exportieren als PDF" ueber die
Arbeitskopie), holt ``uebernehmen`` die neue Fassung an die Stelle des
Originals. LibreOffice schreibt beim Export eine neue Datei; die Angaben des
Programms (XMP und Info-Dict: Kategorie, Betrag, Steuerjahr ...) stehen darin
nicht mehr verlaesslich. Sie werden deshalb nicht dem Export ueberlassen,
sondern aus dem Original gelesen und in die neue Fassung geschrieben, ebenso
die gemerkte Pruefsumme des Originals (Issue #307). Das Original liegt danach
als Sicherungskopie bereit (Rueckgaengig).

Eine signierte PDF wird nicht ersetzt (die Signatur waere weg): Die bearbeitete
Fassung entsteht dann als Kopie daneben.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from src.core.pdf_rotate import _ersetzen_mit_wiederholung, _signiert, tmp_pfad
from src.i18n import current_language, tr
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DOWNLOAD_URL_DE = "https://de.libreoffice.org/download/download/"
DOWNLOAD_URL = "https://www.libreoffice.org/download/download-libreoffice/"

ARBEITSKOPIE_TAGE = 30  # so lange bleiben Arbeitskopien liegen


class KeinePdf(Exception):
    """Die Datei aus LibreOffice ist (noch) keine lesbare PDF."""


@dataclass
class Uebernahme:
    ziel: Path                  # wo die bearbeitete Fassung jetzt liegt
    als_kopie: bool = False     # True: neben dem Original abgelegt, Original unveraendert
    text_verloren: bool = False  # vorher durchsuchbar, jetzt ohne Text (Scan mit Textebene)


def download_url() -> str:
    """Download-Seite von LibreOffice, deutsch bei deutscher Oberflaeche."""
    return DOWNLOAD_URL_DE if current_language().lower().startswith("de") else DOWNLOAD_URL


def arbeitsordner() -> Path:
    from src.utils.platform_paths import get_app_data_dir

    return get_app_data_dir() / "pdf_bearbeiten"


def stand(pfad: Path | str) -> tuple[int, int] | None:
    """Aenderungszeit und Groesse; ``None``, wenn die Datei (gerade) nicht da ist."""
    try:
        st = Path(pfad).stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


def arbeitskopie_anlegen(original: Path | str, ordner: Path | str, vergeben: tuple = ()) -> Path:
    """Kopiert das Original in den Arbeitsordner und liefert den Pfad der Kopie.

    Die Kopie heisst wie das Original (so schlaegt LibreOffice den Namen beim
    Export vor). Namen in ``vergeben`` (laufende Bearbeitungen anderer PDFs
    gleichen Namens) werden gemieden: ``Name (2).pdf``.
    """
    original, ordner = Path(original), Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    belegt = {str(n).casefold() for n in vergeben}
    name, nr = original.name, 1
    while name.casefold() in belegt:
        nr += 1
        name = f"{original.stem} ({nr}){original.suffix}"
    kopie = ordner / name
    shutil.copyfile(str(original), str(kopie))
    return kopie


def alte_arbeitskopien_entfernen(ordner: Path | str, behalten: tuple = ()) -> None:
    """Raeumt Arbeitskopien weg, die seit ``ARBEITSKOPIE_TAGE`` Tagen niemand angefasst hat."""
    ordner = Path(ordner)
    if not ordner.is_dir():
        return
    grenze = time.time() - ARBEITSKOPIE_TAGE * 86400
    bleibt = {Path(p) for p in behalten}
    for eintrag in ordner.iterdir():
        try:
            if eintrag.is_file() and eintrag not in bleibt and eintrag.stat().st_mtime < grenze:
                eintrag.unlink()
        except OSError as e:
            logger.warning("Alte Arbeitskopie nicht entfernt: %s (%s)", eintrag, e)


def starten(soffice: str, datei: Path | str) -> None:
    """Oeffnet ``datei`` in LibreOffice (eine PDF landet dort von selbst in Draw).

    Gewartet wird nicht: Laeuft LibreOffice schon, reicht der Aufruf die Datei
    nur weiter und endet sofort.
    """
    from src.utils.platform_paths import neutraler_startordner

    optionen = {}
    if sys.platform == "win32":
        optionen["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(  # noqa: S603 - Pfad stammt aus finde_libreoffice, kein Shell-Aufruf
        [str(soffice), str(datei)],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        cwd=neutraler_startordner(),
        **optionen,
    )


def _seiten_und_text(pfad: Path) -> tuple[int, bool]:
    """Seitenzahl und ob irgendeine Seite Text traegt."""
    import pymupdf

    with pymupdf.open(str(pfad)) as doc:
        if doc.needs_pass:
            raise KeinePdf(tr("Die PDF ist mit einem Passwort geschützt."))
        hat_text = any(seite.get_text().strip() for seite in doc)
        return doc.page_count, hat_text


def ist_fertige_pdf(pfad: Path | str) -> bool:
    """True, wenn sich die Datei als PDF mit mindestens einer Seite oeffnen laesst.

    Waehrend LibreOffice noch schreibt, ist sie das nicht.
    """
    try:
        return _seiten_und_text(Path(pfad))[0] > 0
    except Exception:  # noqa: BLE001 - halb geschrieben, gesperrt, keine PDF
        return False


def _kopie_pfad(original: Path) -> Path:
    """Freier Name neben dem Original: ``Name (bearbeitet).pdf``, ``Name (bearbeitet 2).pdf`` ..."""
    wort = tr("bearbeitet")
    kandidat = original.with_name(f"{original.stem} ({wort}){original.suffix}")
    nr = 1
    while kandidat.exists():
        nr += 1
        kandidat = original.with_name(f"{original.stem} ({wort} {nr}){original.suffix}")
    return kandidat


def _angaben_uebertragen(original: Path, neu: Path) -> None:
    """Schreibt die Angaben des Programms aus ``original`` in ``neu`` (dort fehlen sie nach dem Export)."""
    import pikepdf

    from src.core import pdf_metadata
    from src.core.duplikate import ORIGINAL_SCHLUESSEL

    schluessel = "/" + ORIGINAL_SCHLUESSEL
    try:
        with pikepdf.open(str(original)) as alt:
            pruefsumme = alt.docinfo.get(schluessel) if alt.docinfo else None
            pruefsumme = str(pruefsumme) if pruefsumme is not None else None
    except Exception as e:  # noqa: BLE001 - dann eben ohne; die Angaben unten zaehlen
        logger.warning("Gemerkte Pruefsumme von %s nicht gelesen (%s)", original.name, e)
        pruefsumme = None
    if pruefsumme:
        # vor write_metadata: das traegt sonst die Pruefsumme der bearbeiteten Fassung als "Original" ein
        with pikepdf.open(str(neu), allow_overwriting_input=True) as pdf:
            pdf.docinfo[schluessel] = pruefsumme
            pdf.save()
    angaben = pdf_metadata.read_metadata(original)
    if angaben is not None and angaben.has_any_data():
        if not pdf_metadata.write_metadata(neu, angaben):
            raise OSError(tr("Die Angaben ließen sich nicht in die bearbeitete PDF schreiben."))


def uebernehmen(original: Path | str, bearbeitet: Path | str, sicherung: Path | str) -> Uebernahme:
    """Holt die in LibreOffice gespeicherte Fassung an die Stelle des Originals.

    ``bearbeitet`` (die Arbeitskopie) bleibt unveraendert liegen. Die Angaben
    des Programms kommen aus dem Original in die neue Fassung. Das Original
    liegt danach unter ``sicherung`` (der Ordner wird angelegt). Ist das
    Original signiert, bleibt es unveraendert und die neue Fassung entsteht als
    Kopie daneben; ``sicherung`` wird dann nicht angelegt.

    Raises:
        KeinePdf: ``bearbeitet`` laesst sich nicht als PDF oeffnen.
        FileNotFoundError: das Original liegt nicht mehr am alten Ort.
        PermissionError: Original auch nach mehreren Versuchen gesperrt.
    """
    import pikepdf

    original, bearbeitet, sicherung = Path(original), Path(bearbeitet), Path(sicherung)
    if not original.is_file():
        raise FileNotFoundError(2, tr("Datei nicht vorhanden"), str(original))
    try:
        seiten, hat_text = _seiten_und_text(bearbeitet)
    except KeinePdf:
        raise
    except Exception as e:  # noqa: BLE001
        raise KeinePdf(str(e)) from e
    if seiten < 1:
        raise KeinePdf(tr("Die PDF hat keine Seiten."))
    try:
        hatte_text = _seiten_und_text(original)[1]
    except Exception:  # noqa: BLE001 - nur fuer den Hinweis
        hatte_text = False
    try:
        with pikepdf.open(str(original)) as pdf:
            signiert = _signiert(pdf)
    except Exception:  # noqa: BLE001 - im Zweifel wie bisher ersetzen
        signiert = False

    tmp = tmp_pfad(original)
    gesichert = False
    try:
        # Die Angaben werden abseits eingetragen (write_metadata schreibt nur in Dateien, die
        # auf .pdf enden); in den Ordner des Originals kommt erst die fertige Datei.
        with tempfile.TemporaryDirectory(prefix="psm_bearbeiten_") as zwischen:
            fertig = Path(zwischen) / "bearbeitet.pdf"
            shutil.copyfile(str(bearbeitet), str(fertig))
            _angaben_uebertragen(original, fertig)
            shutil.copyfile(str(fertig), str(tmp))
        if signiert:
            ziel = _kopie_pfad(original)
            tmp.replace(ziel)
            return Uebernahme(ziel, als_kopie=True, text_verloren=hatte_text and not hat_text)
        sicherung.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(original), str(sicherung))
        gesichert = True
        _ersetzen_mit_wiederholung(original, tmp)
    except Exception:
        if gesichert:  # nichts geaendert: die Kopie wird nicht gebraucht
            sicherung.unlink(missing_ok=True)
        raise
    finally:
        tmp.unlink(missing_ok=True)
    return Uebernahme(original, text_verloren=hatte_text and not hat_text)
