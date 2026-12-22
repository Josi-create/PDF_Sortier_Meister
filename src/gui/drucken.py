"""Druckdialog für PDFs und bestätigter Systemdruck für andere Dateien."""
import os
from pathlib import Path
import subprocess
import sys

from PyQt6.QtCore import QBuffer, QIODevice, QRect, Qt
from PyQt6.QtGui import QPainter
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from PyQt6.QtWidgets import QMessageBox

from src.i18n import tr
from src.utils.platform_paths import neutraler_startordner


def kachel_druckaktion(kachel, menu):
    auswahl = getattr(kachel.window(), "selected_pdfs", None) or []
    pfade = list(auswahl) if kachel.pdf_path in auswahl else [kachel.pdf_path]
    titel = (tr("Ausgewählte drucken ({n})…").format(n=len(pfade))
             if len(pfade) > 1 else tr("Drucken…"))
    menu.addAction(titel, lambda: drucken(kachel, pfade))


def drucken(parent, pfade: list[Path], vorschau=None):
    """Je PDF ein Dialog. Abbrechen beendet auch den restlichen Stapel."""
    for pfad in pfade:
        try:
            if vorschau is not None or pfad.suffix.lower() == ".pdf":
                if not _pdf(parent, pfad, vorschau):
                    return
            else:
                frage = tr("„{name}“ zum Drucken an das System übergeben? Der Druck kann sofort starten.").format(
                    name=pfad.name)
                if QMessageBox.question(parent, tr("Drucken"), frage,
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                        QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                    return
                if sys.platform == "win32":
                    os.startfile(str(pfad.absolute()), "print", cwd=neutraler_startordner())
                else:
                    subprocess.run(["lp", str(pfad.absolute())], cwd=neutraler_startordner(), check=True, timeout=30)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            QMessageBox.warning(parent, tr("Drucken"), tr("Druck fehlgeschlagen für {name}: {fehler}").format(
                name=pfad.name, fehler=exc))
            return


def _pdf(parent, pfad, vorschau):
    from PyQt6.QtPdf import QPdfDocument

    # Eigene Momentaufnahme, auch bei Auswahlwechsel im modalen Dialog.
    puffer = QBuffer()
    puffer.setData(vorschau if vorschau is not None else pfad.read_bytes())
    puffer.open(QIODevice.OpenModeFlag.ReadOnly)
    dokument = QPdfDocument(None)
    dokument.load(puffer)
    if dokument.status() != QPdfDocument.Status.Ready or not dokument.pageCount():
        raise RuntimeError(tr("PDF konnte nicht geladen werden."))
    drucker = QPrinter()
    drucker.setDocName(pfad.name)
    dialog = QPrintDialog(drucker, parent)
    dialog.setMinMax(1, dokument.pageCount())
    try:
        if not dialog.exec():
            return False
        _seiten(drucker, dokument)
        return True
    finally:
        dialog.deleteLater()


def _seiten(drucker, dokument):
    fehler = tr("Seite konnte nicht gedruckt werden.")
    maler = QPainter()
    if not maler.begin(drucker):
        raise RuntimeError(fehler)
    try:
        bereich = maler.viewport()
        # Raster auf etwa 300 dpi begrenzen, unabhängig vom Druckertreiber.
        raster = bereich.size() * min(1., 300 / drucker.resolution(), 5000 / max(bereich.width(), bereich.height()))
        seiten = range(drucker.fromPage() or 1, (drucker.toPage() or dokument.pageCount()) + 1)
        if drucker.pageOrder() == QPrinter.PageOrder.LastPageFirst:
            seiten = reversed(seiten)
        for i, nummer in enumerate(seiten):
            if i and not drucker.newPage():
                raise RuntimeError(fehler)
            groesse = dokument.pagePointSize(nummer - 1).toSize()
            modus = Qt.AspectRatioMode.KeepAspectRatio
            bild = dokument.render(nummer - 1, groesse.scaled(raster, modus))
            if bild.isNull():
                raise RuntimeError(fehler)
            ziel = QRect(bereich.topLeft(), groesse.scaled(bereich.size(), modus))
            ziel.moveCenter(bereich.center())
            maler.drawImage(ziel, bild)
    except Exception:
        drucker.abort()
        raise
    finally:
        ok = maler.end()
    if not ok:
        raise RuntimeError(fehler)
