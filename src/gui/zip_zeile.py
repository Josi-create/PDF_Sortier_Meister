"""ZIP-Dateien im Scan-Bereich (Issue #629): Zeile bei den Ordnern, Oeffnen und Entpacken.

Die Zeile sieht aus wie eine Ordnerzeile (Symbol, Name, Zaehler), nimmt aber
keine Dateien an und laesst sich nicht verschieben: Ein ZIP wird nie veraendert.
Doppelklick oeffnet es wie einen Ordner (``zip_oeffnen``), der Rechtsklick bietet
zusaetzlich „Alles entpacken“ in einen Ordner neben dem ZIP. Die Arbeit selbst
macht ``src.core.zip_ansicht``.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QApplication, QMenu, QMessageBox, QProgressDialog

from src.core import zip_ansicht
from src.gui.folder_tile import FolderTileWidget
from src.gui.pfad_aktionen import PFAD_KOPIEREN_TEXT, oeffnen_text
from src.i18n import tr


def zaehler_text(inhalt: Optional[zip_ansicht.ZipInhalt]) -> str:
    """Rechts in der Zeile: „ZIP · 12 Dateien“ (oder „ZIP · beschädigt“)."""
    if inhalt is None:
        return tr("ZIP · beschädigt")
    n = len(inhalt.dateien)
    return (tr("ZIP · {anzahl} Datei") if n == 1 else tr("ZIP · {anzahl} Dateien")).format(anzahl=n)


class ZipZeileWidget(FolderTileWidget):
    """Zeile fuer eine ZIP-Datei unter den Ordnerzeilen (Issue #629)."""

    entpacken_requested = pyqtSignal(Path)  # Rechtsklick „Alles entpacken“

    def __init__(self, zip_pfad: Path, inhalt: Optional[zip_ansicht.ZipInhalt], parent=None):
        self.inhalt = inhalt
        super().__init__(zip_pfad, pdf_count=None, is_parent=False, parent=parent)

    def _setup_ui(self):
        super()._setup_ui()
        self.setAcceptDrops(False)  # in ein ZIP wird nichts gelegt
        self.icon_label.setText("🗜")
        self.count_label.setText(zaehler_text(self.inhalt))
        self.setToolTip(tr(
            "{pfad}\nZIP-Datei. Doppelklick öffnet sie wie einen Ordner: Die PDFs und Bilder darin "
            "lassen sich wegsortieren.\nDie ZIP-Datei selbst bleibt unverändert."
        ).format(pfad=self.folder_path))

    # Keine Markierung, kein Ziehen: ein ZIP ist kein Ordner, den man verschiebt
    @property
    def markiert(self) -> bool:
        return False

    @markiert.setter
    def markiert(self, wert: bool):
        pass

    def mousePressEvent(self, event):
        self._drag_start = None  # kein Ziehen starten
        super(FolderTileWidget, self).mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._doppelklick = False
        super(FolderTileWidget, self).mouseReleaseEvent(event)

    def contextMenuEvent(self, event):
        self._build_context_menu().exec(event.globalPos())

    def _build_context_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.addAction(tr("🗜 Öffnen")).triggered.connect(lambda: self.double_clicked.emit(self.folder_path))
        entpacken = menu.addAction(tr("Alles entpacken nach „{name}“").format(
            name=zip_ansicht.entpack_ziel(self.folder_path).name))
        entpacken.setToolTip(tr("Legt einen neuen Ordner neben die ZIP-Datei; die ZIP-Datei bleibt erhalten."))
        entpacken.triggered.connect(lambda: self.entpacken_requested.emit(self.folder_path))
        menu.addSeparator()
        menu.addAction(oeffnen_text()).triggered.connect(self._open_in_file_manager)
        menu.addAction(PFAD_KOPIEREN_TEXT).triggered.connect(self._copy_path)
        return menu


def inhalt_oder_none(zip_pfad: Path) -> Optional[zip_ansicht.ZipInhalt]:
    try:
        return zip_ansicht.inhalt_lesen(zip_pfad)
    except zip_ansicht.ZipFehler:
        return None


# --- Ablauf im Hauptfenster -----------------------------------------------------

def _mit_fortschritt(fenster, titel: str, arbeit):
    """Fuehrt ``arbeit(fortschritt)`` mit einem Fortschrittsfenster aus (Abbrechen moeglich)."""
    dialog = QProgressDialog(titel, tr("Abbrechen"), 0, 0, fenster)
    dialog.setWindowTitle(tr("ZIP-Datei"))
    dialog.setWindowModality(Qt.WindowModality.WindowModal)
    dialog.setMinimumDuration(400)

    def fortschritt(erledigt: int, gesamt: int) -> bool:
        dialog.setMaximum(max(gesamt, 1))
        dialog.setValue(min(erledigt, max(gesamt, 1)))
        QApplication.processEvents()
        return not dialog.wasCanceled()

    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        return arbeit(fortschritt)
    finally:
        QApplication.restoreOverrideCursor()
        dialog.close()
        dialog.deleteLater()


def _hinweise(inhalt: zip_ansicht.ZipInhalt) -> list[str]:
    teile = []
    if inhalt.nicht_unterstuetzt:
        teile.append(tr("{anzahl} andere Dateien ausgeblendet").format(anzahl=inhalt.nicht_unterstuetzt))
    if inhalt.zips:
        teile.append(tr("{anzahl} ZIP im ZIP nicht geöffnet").format(anzahl=inhalt.zips))
    if inhalt.verschluesselt:
        teile.append(tr("{anzahl} verschlüsselte Dateien übersprungen").format(anzahl=inhalt.verschluesselt))
    if inhalt.unsicher:
        teile.append(tr("{anzahl} Einträge mit unzulässigem Pfad übersprungen").format(anzahl=inhalt.unsicher))
    return teile


def _fehler_melden(fenster, zip_pfad: Path, fehler: Exception) -> None:
    if isinstance(fehler, zip_ansicht.ZipAbgebrochen):
        fenster.statusbar.showMessage(tr("Entpacken abgebrochen: {name}").format(name=zip_pfad.name), 4000)
        return
    QMessageBox.warning(fenster, tr("ZIP-Datei"), tr("„{name}“ lässt sich nicht öffnen.\n\n{grund}").format(
        name=zip_pfad.name, grund=fehler))


def zip_oeffnen(fenster, zip_pfad: Path) -> Optional[Path]:
    """Doppelklick auf ein ZIP: Inhalt in den Arbeitsordner entpacken und dorthin wechseln."""
    zip_pfad = Path(zip_pfad)
    if not zip_pfad.is_file():
        fenster.statusbar.showMessage(tr("Datei existiert nicht mehr: {name}").format(name=zip_pfad.name), 3000)
        fenster.load_pdfs()
        return None
    try:
        ergebnis = _mit_fortschritt(
            fenster, tr("„{name}“ wird geöffnet …").format(name=zip_pfad.name),
            lambda f: zip_ansicht.ansicht_oeffnen(zip_pfad, f))
    except zip_ansicht.ZipFehler as e:
        _fehler_melden(fenster, zip_pfad, e)
        return None
    if not ergebnis.schon_offen and ergebnis.inhalt.verschluesselt and not ergebnis.dateien:
        QMessageBox.information(fenster, tr("ZIP-Datei"), tr(
            "„{name}“ ist mit einem Kennwort geschützt. PDF Sortier Meister kann verschlüsselte "
            "ZIP-Dateien nicht öffnen; bitte mit dem Dateimanager entpacken.").format(name=zip_pfad.name))
        return None
    fenster._navigate_to_folder(ergebnis.ordner)
    text = tr("ZIP geöffnet: {name}").format(name=zip_pfad.name)
    teile = _hinweise(ergebnis.inhalt) if not ergebnis.schon_offen else []
    if teile:
        text += " (" + ", ".join(teile) + ")"
    fenster.statusbar.showMessage(text, 8000)
    return ergebnis.ordner


def zip_entpacken(fenster, zip_pfad: Path) -> Optional[Path]:
    """Rechtsklick „Alles entpacken“: neuer Ordner neben dem ZIP, danach dorthin wechseln."""
    zip_pfad = Path(zip_pfad)
    try:
        ergebnis = _mit_fortschritt(
            fenster, tr("„{name}“ wird entpackt …").format(name=zip_pfad.name),
            lambda f: zip_ansicht.alles_entpacken(zip_pfad, f))
    except zip_ansicht.ZipFehler as e:
        _fehler_melden(fenster, zip_pfad, e)
        return None
    fenster._navigate_to_folder(ergebnis.ordner)
    text = tr("Entpackt nach: {name}").format(name=ergebnis.ordner.name)
    teile = _hinweise(ergebnis.inhalt)
    if teile:
        text += " (" + ", ".join(teile) + ")"
    fenster.statusbar.showMessage(text, 8000)
    return ergebnis.ordner


def erzeuge_zeilen(fenster, ordner: Optional[Path]) -> list[ZipZeileWidget]:
    """ZIP-Zeilen fuer ``ordner`` mit verbundenen Signalen."""
    if not ordner:
        return []
    zeilen = []
    for pfad in zip_ansicht.zip_dateien(ordner):
        zeile = ZipZeileWidget(pfad, inhalt_oder_none(pfad))
        zeile.double_clicked.connect(lambda p, f=fenster: zip_oeffnen(f, p))
        zeile.entpacken_requested.connect(lambda p, f=fenster: zip_entpacken(f, p))
        zeilen.append(zeile)
    return zeilen
