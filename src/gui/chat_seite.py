"""Hauptreiter „Chat“ (Issue #548): links das Gespräch, rechts die PDF-Vorschau.

Aufgebaut wie der Reiter „Suche“. Die Vorschau zeigt das Dokument, über das man
spricht: das Bezugsdokument oder die Hauptquelle einer Antwort (auf der richtigen
Seite). Sie ersetzt den Umweg über die Vorschau im Reiter „Sortieren“ (#297, #355).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QSplitter, QVBoxLayout, QWidget

from src.gui.pdf_preview_widget import PdfPreviewWidget
from src.i18n import tr


class ChatSeite(QWidget):
    """Chat (links) und eigene Vorschau (rechts) als ein Hauptreiter."""

    open_external_requested = pyqtSignal(Path)

    def __init__(self, chat_view, parent=None) -> None:
        super().__init__(parent)
        self.chat_view = chat_view
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(chat_view)
        self.vorschau = PdfPreviewWidget(self, compact=False)
        # Qt verschiebt die bestehende Leiste samt Ordnermenue aus der Chatspalte.
        self.vorschau.layout().insertWidget(0, chat_view.angezeigt_leiste)
        self.vorschau.sortieren_aktion = chat_view.im_ordner_anzeigen_requested.emit
        self.vorschau.document_loaded.connect(self._geladen)
        self.vorschau.open_external_requested.connect(self.open_external_requested)
        self.splitter.addWidget(self.vorschau)
        self.splitter.setStretchFactor(0, 4)
        self.splitter.setStretchFactor(1, 5)
        self.splitter.setSizes([460, 560])
        layout.addWidget(self.splitter)
        self._seite_vorgemerkt: Optional[tuple[Path, int]] = None
        self.leeren()

    def zeige(self, pfad, seite: int = 0) -> None:
        """PDF in der Vorschau zeigen, ``seite`` 1-basiert (0 = erste bzw. aktuelle Seite)."""
        pfad = Path(pfad)
        seite = int(seite) if seite and int(seite) > 0 else 0
        if self.vorschau.current_path == pfad and self.vorschau.is_showing_document():
            self._seite_vorgemerkt = None
            if seite:
                self.vorschau.go_to_page(seite - 1)
            return
        self._seite_vorgemerkt = (pfad, seite) if seite else None
        self.vorschau.load_pdf(pfad)
        self.chat_view.set_angezeigt(pfad)

    def leeren(self) -> None:
        """Keine Vorschau: Hinweis statt Dokument."""
        self._seite_vorgemerkt = None
        self.vorschau.clear()
        self.vorschau.show_message(
            tr("Hier erscheint das Dokument, über das der Chat spricht: die PDF des Bezugs "
               "oder die Quelle einer Antwort.")
        )
        self.chat_view.set_angezeigt(None)

    def zeigt(self) -> Optional[Path]:
        """Pfad des Dokuments in der Vorschau (oder None)."""
        return self.vorschau.current_path if self.vorschau.is_showing_document() else None

    def _geladen(self, pfad: Path) -> None:
        vorgemerkt, self._seite_vorgemerkt = self._seite_vorgemerkt, None
        if vorgemerkt and Path(pfad) == vorgemerkt[0]:
            self.vorschau.go_to_page(vorgemerkt[1] - 1)
