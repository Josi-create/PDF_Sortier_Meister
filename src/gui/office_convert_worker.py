"""Word/Excel -> PDF im Hintergrund (Issue #9).

Word oder LibreOffice brauchen einige Sekunden je Datei; der Thread wandelt
die Dateien nacheinander um und meldet am Ende alle Ergebnisse auf einmal.

GPL-3.0-or-later - Copyright (c) 2026
"""

from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

# Modulweit importieren (siehe ocr_neu_worker: keine Lazy-Imports im Thread)
from src.core import eml_ansicht
from src.core.office_convert import umwandeln
from src.core.office_vorschau import vorschau_pdf


class OfficeConvertWorker(QThread):
    """Wandelt .docx/.xlsx in PDF um; die Originale bleiben unveraendert."""

    # Fortschritt: (Nummer ab 1, Anzahl, aktuelle Datei)
    fortschritt = pyqtSignal(int, int, Path)
    # Ergebnis: [(Quelle, UmwandlungsErgebnis | None, Fehlertext | None), ...]
    fertig = pyqtSignal(list)

    def __init__(self, paths: list[Path], pdfa: bool = False, parent=None):
        super().__init__(parent)
        self.paths = [Path(p) for p in paths]
        self.pdfa = pdfa

    def run(self):
        ergebnisse = []
        for i, path in enumerate(self.paths, start=1):
            if self.isInterruptionRequested():
                break
            self.fortschritt.emit(i, len(self.paths), path)
            try:
                ergebnisse.append((path, umwandeln(path, pdfa=self.pdfa), None))
            except Exception as e:  # noqa: BLE001 - je Datei melden, nie den Thread verlieren
                ergebnisse.append((path, None, str(e)))
        self.fertig.emit(ergebnisse)


class OfficeVorschauWorker(QThread):
    """Erzeugt im Hintergrund das temporaere Vorschau-PDF einer .docx/.xlsx (Cache, siehe office_vorschau)."""

    # (Quelle, Vorschau-PDF oder None, Fehlertext oder None)
    fertig = pyqtSignal(Path, object, object)
    mail_anhaenge = pyqtSignal(Path, int)

    def __init__(self, path: Path, parent=None):
        super().__init__(parent)
        self.path = Path(path)

    def run(self):
        try:
            if eml_ansicht.ist_mail(self.path):
                self.mail_anhaenge.emit(self.path, eml_ansicht.pdf_anhang_anzahl(self.path))
            self.fertig.emit(self.path, vorschau_pdf(self.path), None)
        except Exception as e:  # noqa: BLE001 - als Hinweis in der Vorschau anzeigen
            self.fertig.emit(self.path, None, str(e))
