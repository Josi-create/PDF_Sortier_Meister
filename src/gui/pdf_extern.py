"""Kontextmenue "PDF bearbeiten (LibreOffice)…" (Issue #335).

Oeffnet eine Arbeitskopie der PDF in LibreOffice Draw und holt die dort
gespeicherte Fassung zurueck (``src.core.pdf_extern``). Fehlt LibreOffice,
nennt ein Hinweisfenster die Download-Seite.

Das Hauptfenster wartet nicht auf LibreOffice: Ein Takt sieht alle paar
Sekunden nach, ob sich eine Arbeitskopie geaendert hat. Erst wenn sie zwei
Takte lang gleich bleibt und sich als PDF oeffnen laesst, wird sie uebernommen
(LibreOffice schreibt grosse Dateien nicht in einem Zug). Es geht dabei kein
Fenster auf; das Ergebnis steht in der Statuszeile, Strg+Z holt den alten Stand
zurueck.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QCheckBox, QMessageBox

from src.core import pdf_extern
from src.core.office_convert import finde_libreoffice
from src.gui import seiten_bearbeiten
from src.i18n import tr
from src.utils.logging_config import get_logger
from src.utils.platform_paths import adresse_oeffnen

logger = get_logger(__name__)

TAKT_MS = 2000
HINWEIS_SCHLUESSEL = "pdf_bearbeiten_hinweis_abgehakt"


@dataclass
class Sitzung:
    """Eine PDF, die gerade (oder in diesem Programmlauf schon einmal) in LibreOffice liegt."""
    original: Path
    kopie: Path
    bekannt: tuple[int, int] | None            # Stand der Arbeitskopie, der schon verarbeitet ist
    anwaerter: tuple[int, int] | None = None   # neuer Stand, muss einen Takt lang halten


def titel() -> str:
    return tr("PDF bearbeiten")


def _sitzungen(main) -> list[Sitzung]:
    liste = getattr(main, "_pdf_extern_sitzungen", None)
    if liste is None:
        liste = main._pdf_extern_sitzungen = []
    return liste


def _libreoffice_fehlt(main) -> None:
    """Hinweisfenster mit Knopf zur Download-Seite. Tests ersetzen diese Funktion."""
    url = pdf_extern.download_url()
    box = QMessageBox(main)
    box.setIcon(QMessageBox.Icon.Information)
    box.setWindowTitle(titel())
    box.setText(tr("Zum Bearbeiten einer PDF wird LibreOffice gebraucht. Es ist auf diesem Rechner nicht zu finden."))
    box.setInformativeText(
        tr("LibreOffice ist kostenlos. So geht es weiter:\n"
           "1. Download-Seite öffnen und LibreOffice herunterladen.\n"
           "2. Die heruntergeladene Datei starten und die Installation mit den Vorgaben durchklicken.\n"
           "3. Hier noch einmal „PDF bearbeiten“ wählen. Einzurichten ist nichts weiter.\n\n"
           "Download-Seite: {url}").format(url=url))
    oeffnen = box.addButton(tr("Download-Seite öffnen"), QMessageBox.ButtonRole.AcceptRole)
    box.addButton(QMessageBox.StandardButton.Close)
    box.exec()
    if box.clickedButton() is oeffnen:
        if not adresse_oeffnen(url):
            main.statusbar.showMessage(tr("Die Seite ließ sich nicht öffnen: {url}").format(url=url), 8000)


def _hinweis(main, name: str) -> bool:
    """Erklaert den Ablauf, bis der Anwender ihn abhakt. ``False`` bei Abbruch. Tests ersetzen diese Funktion."""
    if main.config.get(HINWEIS_SCHLUESSEL, False):
        return True
    box = QMessageBox(main)
    box.setIcon(QMessageBox.Icon.Information)
    box.setWindowTitle(titel())
    box.setText(tr("„{name}“ wird in LibreOffice Draw geöffnet.").format(name=name))
    box.setInformativeText(
        tr("So kommt die Änderung zurück: In LibreOffice „Datei > Exportieren als PDF…“ wählen, "
           "Ordner und Namen so lassen, wie sie vorgeschlagen werden, und das Überschreiben "
           "bestätigen. PDF Sortier Meister ersetzt dann die PDF durch die neue Fassung und trägt "
           "seine Angaben (Kategorie, Betrag, Steuerjahr …) wieder ein. Strg+Z holt die alte "
           "Fassung zurück.\n\n"
           "LibreOffice arbeitet mit einer Kopie. Bis zum Exportieren bleibt Ihre PDF unverändert. "
           "Speichern Sie unter einem anderen Namen oder in einem anderen Ordner, entsteht dort "
           "eine eigene Datei ohne diese Angaben.\n\n"
           "Gescannte Seiten sind Bilder: Dort können Sie etwas darüber zeichnen oder schreiben, "
           "den gescannten Text selbst aber nicht ändern."))
    abhaken = QCheckBox(tr("Diesen Hinweis nicht mehr anzeigen"))
    box.setCheckBox(abhaken)
    box.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
    weiter = box.exec() == QMessageBox.StandardButton.Ok
    if weiter and abhaken.isChecked():
        main.config.set(HINWEIS_SCHLUESSEL, True)
    return weiter


def bearbeiten(main, pdf_path: Path) -> bool:
    """Kontextmenue "PDF bearbeiten (LibreOffice)…". ``True``, wenn LibreOffice gestartet wurde."""
    pdf_path = Path(pdf_path)
    from src.gui.nicht_lesbar import melden_falls_nicht_lesbar

    if melden_falls_nicht_lesbar(main, titel(), [pdf_path]):
        return False
    soffice = finde_libreoffice()
    if not soffice:
        _libreoffice_fehlt(main)
        return False
    if not _hinweis(main, pdf_path.name):
        return False

    sitzungen = _sitzungen(main)
    ordner = pdf_extern.arbeitsordner()
    pdf_extern.alte_arbeitskopien_entfernen(ordner, behalten=tuple(s.kopie for s in sitzungen))
    main._wait_for_metadata_writes([pdf_path])
    sitzung = next((s for s in sitzungen if s.original == pdf_path), None)
    try:
        if sitzung is None:
            kopie = pdf_extern.arbeitskopie_anlegen(pdf_path, ordner, tuple(s.kopie.name for s in sitzungen))
            sitzung = Sitzung(pdf_path, kopie, pdf_extern.stand(kopie))
            sitzungen.append(sitzung)
        else:
            # zweites Mal in diesem Programmlauf: die Arbeitskopie auf den heutigen Stand bringen.
            # Liegt sie noch offen in LibreOffice (gesperrt), bleibt sie, wie sie ist.
            try:
                import shutil

                shutil.copyfile(str(pdf_path), str(sitzung.kopie))
                sitzung.bekannt, sitzung.anwaerter = pdf_extern.stand(sitzung.kopie), None
            except PermissionError:
                pass
        pdf_extern.starten(soffice, sitzung.kopie)
    except OSError as e:
        QMessageBox.critical(main, tr("Fehler"), tr("LibreOffice konnte nicht gestartet werden:\n{e}").format(e=e))
        return False

    _takt(main).start(TAKT_MS)
    main.statusbar.showMessage(
        tr("{name} ist in LibreOffice geöffnet. Nach „Exportieren als PDF“ wird die Änderung übernommen.").format(
            name=pdf_path.name), 8000)
    return True


def _takt(main) -> QTimer:
    timer = getattr(main, "_pdf_extern_timer", None)
    if timer is None:
        timer = main._pdf_extern_timer = QTimer(main)
        timer.timeout.connect(lambda: nachsehen(main))
    return timer


def nachsehen(main) -> None:
    """Ein Takt: geaenderte Arbeitskopien uebernehmen, sobald sie fertig geschrieben sind."""
    for sitzung in list(_sitzungen(main)):
        jetzt = pdf_extern.stand(sitzung.kopie)
        if jetzt is None or jetzt == sitzung.bekannt:
            sitzung.anwaerter = None
            continue
        if jetzt != sitzung.anwaerter:
            sitzung.anwaerter = jetzt  # eben erst geaendert: einen Takt abwarten
            continue
        if not pdf_extern.ist_fertige_pdf(sitzung.kopie):
            continue  # LibreOffice schreibt noch (oder es ist keine PDF): naechster Takt
        sitzung.bekannt, sitzung.anwaerter = jetzt, None
        _uebernehmen(main, sitzung)


def _uebernehmen(main, sitzung: Sitzung) -> None:
    original = sitzung.original
    if not original.is_file():
        _sitzungen(main).remove(sitzung)
        main.statusbar.showMessage(
            tr("{name} liegt nicht mehr am alten Ort. Die bearbeitete Fassung liegt hier: {pfad}").format(
                name=original.name, pfad=sitzung.kopie), 15000)
        return
    main._wait_for_metadata_writes([original])
    wurzel = seiten_bearbeiten.sicherungs_ordner()
    sicherung = wurzel / datetime.now().strftime("%Y%m%d-%H%M%S-%f") / original.name
    try:
        ergebnis = pdf_extern.uebernehmen(original, sitzung.kopie, sicherung)
    except PermissionError:
        sitzung.bekannt = None  # beim naechsten Takt noch einmal versuchen
        main.statusbar.showMessage(
            tr("{name}: Die Datei ist geöffnet oder gesperrt. Die Änderung wird gleich noch einmal übernommen.").format(
                name=original.name), 6000)
        return
    except Exception as e:  # noqa: BLE001 - kein Fenster: der Anwender sitzt gerade in LibreOffice
        logger.warning("Bearbeitete Fassung von %s nicht uebernommen (%s)", original.name, e)
        main.statusbar.showMessage(
            tr("{name}: Die Änderung aus LibreOffice ließ sich nicht übernehmen ({e}).").format(
                name=original.name, e=e), 15000)
        return
    seiten_bearbeiten._alte_sicherungen_entfernen(wurzel)

    if ergebnis.als_kopie:
        text = tr("{name} ist signiert und bleibt unverändert. Die bearbeitete Fassung liegt daneben: {kopie}").format(
            name=original.name, kopie=ergebnis.ziel.name)
        main.load_pdfs()
    else:
        was = tr("{name}: in LibreOffice bearbeitet").format(name=original.name)
        main._push_undo({"type": "seiten", "path": original, "sicherung": sicherung, "description": was})
        main._pdf_inhalt_geaendert(original)
        text = tr("{desc} (Ctrl+Z macht es rückgängig)").format(desc=was)
    if ergebnis.text_verloren:
        text += " " + tr("Der Text der Seiten ist nicht mehr durchsuchbar: Rechtsklick > „OCR neu durchführen“.")
    main.statusbar.showMessage(text, 15000)
