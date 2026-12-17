"""
Ordner-Widget für PDF Sortier Meister

Zeigt einen Zielordner als Kachel an.
"""

import os
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal, QVariantAnimation, QRectF
from PyQt6.QtGui import (
    QMouseEvent, QCursor, QDragEnterEvent, QDropEvent,
    QPainter, QPen, QConicalGradient, QColor,
)

from src.core.office_convert import ist_sortierbar
from src.core.systemordner import ist_system_eintrag
from src.gui.farben import stil
from src.gui.hierhin_kopieren import drop_aktion_setzen, kopier_eintrag
from PyQt6.QtWidgets import (
    QFrame,
    QVBoxLayout,
    QLabel,
    QMenu,
)
from src.i18n import tr

# Ab dieser Konfidenz bekommt der beste Vorschlag den Regenbogenrahmen (Issue #32)
REGENBOGEN_SCHWELLE = 0.85
_REGENBOGEN_PERIODE_MS = 4000  # eine volle Umdrehung, ruhig
_REGENBOGEN_FRAME_MS = 33  # ca. 30 fps


def unterordner(ordner: Path) -> list[str]:
    """Namen der sichtbaren Unterordner, alphabetisch (Issue #344); bei Lesefehlern leer.

    Wie im Ordnerbaum: Papierkorb- und Systemordner fehlen (Issue #633), Verknuepfungen auf Ordner
    (OneDrive-Junction) zaehlen mit.
    """
    try:
        with os.scandir(ordner) as eintraege:
            namen = [e.name for e in eintraege if e.is_dir() and not ist_system_eintrag(e)]
    except OSError:
        return []
    return sorted(namen, key=str.casefold)


class FolderWidget(QFrame):
    """Widget zur Anzeige eines Zielordners."""

    # Signale
    clicked = pyqtSignal(Path)  # Ordner wurde angeklickt
    double_clicked = pyqtSignal(Path)  # Ordner wurde doppelgeklickt
    pdf_dropped = pyqtSignal(Path, Path)  # PDF wurde auf Ordner gezogen (pdf_path, folder_path)
    remove_requested = pyqtSignal(Path)  # Ordner soll entfernt werden
    copy_here_requested = pyqtSignal(Path)  # Menue "Hierhin kopieren" (Issue #179)
    pdf_copy_dropped = pyqtSignal(list, Path)  # Strg+Drop: (Dateien, Ordner), Issue #179
    show_in_tree_requested = pyqtSignal(Path)  # Vorschlag: "Im Baum zeigen" (Issue #427)
    move_to_subfolder_requested = pyqtSignal(Path)  # Vorschlag: in einen Unterordner (Issue #344)
    new_subfolder_requested = pyqtSignal(Path)  # Vorschlag: "Neuer Unterordner…" (Eltern, #344)

    def __init__(self, folder_path: Path, pdf_count: int = 0, parent=None):
        super().__init__(parent)
        self.folder_path = folder_path
        self.pdf_count = pdf_count
        self._selected = False
        self._is_suggestion = False
        self._neu = False  # Issue #116: Vorschlag fuer einen noch nicht vorhandenen Ordner
        self._regenbogen = False
        self._regenbogen_winkel = 0.0
        self._regenbogen_anim: Optional[QVariantAnimation] = None
        self.auswahl_pruefer = None  # Callable[[], list[Path]], setzt das Hauptfenster (#179)

        self.setup_ui()
        self.setAcceptDrops(True)

    def setup_ui(self):
        """Initialisiert die UI-Komponenten."""
        self.setFrameStyle(QFrame.Shape.Box | QFrame.Shadow.Raised)
        self.setLineWidth(1)
        self.setMinimumSize(140, 120)
        self.setMaximumSize(170, 155)  # Mehr Höhe für dreizeilige Namen
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self._update_style()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(3)

        # Ordner-Icon
        self.icon_label = QLabel()
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setText("📁")
        self.icon_label.setStyleSheet("font-size: 36px; background: transparent;")
        layout.addWidget(self.icon_label, alignment=Qt.AlignmentFlag.AlignCenter)

        # Ordnername (dreizeilig für lange Namen)
        self.name_label = QLabel()
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_label.setWordWrap(True)
        self.name_label.setMaximumHeight(48)  # Platz für 3 Zeilen
        self.name_label.setStyleSheet("font-size: 10px; font-weight: bold; line-height: 1.2;")

        # Namen umbrechen statt kürzen - WordWrap übernimmt das
        name = self.folder_path.name
        # Nur kürzen wenn wirklich extrem lang (>50 Zeichen)
        if len(name) > 50:
            name = name[:47] + "..."
        self.name_label.setText(name)
        self.name_label.setToolTip(str(self.folder_path))

        # Standard-Tooltip für die ganze Kachel (main_window.py setzt bei
        # Vorschlägen einen ausführlicheren Tooltip, der diesen ersetzt).
        self.setToolTip(tr("{folder_path}\nAnklicken verschiebt die ausgewählte PDF hierher.").format(folder_path=self.folder_path))

        layout.addWidget(self.name_label)

        # PDF-Anzahl
        self.count_label = QLabel()
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stil(self.count_label, "font-size: 10px; color: $grau_66;")
        self._update_count_label()
        layout.addWidget(self.count_label)

    def _update_count_label(self):
        """Aktualisiert die Anzeige der PDF-Anzahl."""
        if self.pdf_count == 1:
            self.count_label.setText(tr("1 PDF"))
        else:
            self.count_label.setText(tr("{pdf_count} PDFs").format(pdf_count=self.pdf_count))

    def _update_style(self):
        """Aktualisiert den Style basierend auf Status."""
        if self._selected:
            stil(self,
                "FolderWidget { background-color: $gelb_flaeche; border: 2px solid $gelb_rand_kraeftig; border-radius: 8px; }"
            )
        elif self._is_suggestion and self._neu:
            # Neuer Ordner: blau gestrichelt, damit er sich von den gruenen
            # (bestehenden) Vorschlaegen und dem Regenbogen abhebt
            stil(self,
                "FolderWidget { background-color: $neu_flaeche; border: 2px dashed $neu_blau; border-radius: 8px; }"
                "FolderWidget:hover { background-color: $neu_flaeche_hover; }"
            )
        elif self._is_suggestion:
            stil(self,
                "FolderWidget { background-color: $vorschlag_flaeche; border: 2px solid $vorschlag_gruen; border-radius: 8px; }"
                "FolderWidget:hover { background-color: $vorschlag_flaeche_hover; }"
            )
        else:
            stil(self,
                "FolderWidget { background-color: $ordner_flaeche; border: 1px solid $gelb_rand; border-radius: 8px; }"
                "FolderWidget:hover { background-color: $gelb_flaeche_hover; border: 1px solid $gelb_rand_kraeftig; }"
            )

    @property
    def selected(self) -> bool:
        """Gibt zurück, ob das Widget ausgewählt ist."""
        return self._selected

    @selected.setter
    def selected(self, value: bool):
        """Setzt den Auswahlstatus."""
        self._selected = value
        self._update_style()

    @property
    def is_suggestion(self) -> bool:
        """Gibt zurück, ob dies ein vorgeschlagener Ordner ist."""
        return self._is_suggestion

    @is_suggestion.setter
    def is_suggestion(self, value: bool):
        """Markiert diesen Ordner als Vorschlag."""
        self._is_suggestion = value
        self._update_style()

    @property
    def neu(self) -> bool:
        """True, wenn die Kachel einen Ordner vorschlaegt, den es noch nicht gibt."""
        return self._neu

    def set_neu(self, aktiv: bool):
        """Markiert die Kachel als Neuer-Ordner-Vorschlag (Issue #116).

        Ablegen ist erlaubt (Issue #218): der Ordner wird dabei nach Rueckfrage angelegt.
        """
        self._neu = aktiv
        if aktiv:
            self.icon_label.setText("📂")
        self._update_style()

    @property
    def regenbogen(self) -> bool:
        """Gibt zurueck, ob der animierte Regenbogenrahmen aktiv ist."""
        return self._regenbogen

    def set_regenbogen(self, aktiv: bool):
        """Schaltet den animierten Regenbogenrahmen (bester Vorschlag) ein/aus."""
        if aktiv == self._regenbogen:
            return
        self._regenbogen = aktiv
        if aktiv:
            anim = QVariantAnimation(self)
            anim.setStartValue(0.0)
            anim.setEndValue(360.0)
            anim.setDuration(_REGENBOGEN_PERIODE_MS)
            anim.setLoopCount(-1)
            anim.valueChanged.connect(self._on_regenbogen_tick)
            self._regenbogen_anim = anim
            if self.isVisible():
                anim.start()
        else:
            self._stop_regenbogen_anim()
        self.update()

    def _on_regenbogen_tick(self, wert):
        # Auf ca. 30 fps drosseln: nur neu zeichnen, wenn sich der Winkel
        # um mindestens einen Frame-Schritt geaendert hat
        winkel = float(wert)
        schritt = 360.0 * _REGENBOGEN_FRAME_MS / _REGENBOGEN_PERIODE_MS
        if abs(winkel - self._regenbogen_winkel) >= schritt or winkel < self._regenbogen_winkel:
            self._regenbogen_winkel = winkel
            self.update()

    def _stop_regenbogen_anim(self):
        if self._regenbogen_anim is not None:
            self._regenbogen_anim.stop()
            self._regenbogen_anim.deleteLater()
            self._regenbogen_anim = None

    def showEvent(self, event):
        super().showEvent(event)
        if self._regenbogen_anim is not None:
            self._regenbogen_anim.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        if self._regenbogen_anim is not None:
            self._regenbogen_anim.pause()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._regenbogen:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        grad = QConicalGradient(rect.center(), -self._regenbogen_winkel)
        for i in range(7):
            grad.setColorAt(i / 6, QColor.fromHsv(int(i % 6 * 60), 200, 255))
        pen = QPen(grad, 3)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, 8, 8)
        painter.end()

    def set_pdf_count(self, count: int):
        """Aktualisiert die PDF-Anzahl."""
        self.pdf_count = count
        self._update_count_label()

    def mousePressEvent(self, event: QMouseEvent):
        """Behandelt Mausklicks."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.folder_path)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        """Behandelt Doppelklicks."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit(self.folder_path)
        super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event):
        """Zeigt das Kontextmenü an."""
        self._build_context_menu().exec(event.globalPos())

    def _build_context_menu(self) -> QMenu:
        """Baut das Kontextmenue (getrennt, damit es testbar ist)."""
        menu = QMenu(self)

        # Issue #179: ausgewaehlte Datei hierhin kopieren statt verschieben
        # (auch bei einem neuen Ordner, den es noch nicht gibt: er wird dabei angelegt)
        kopier_eintrag(menu, self.auswahl_pruefer, lambda: self.copy_here_requested.emit(self.folder_path))
        menu.addSeparator()

        # Issue #344: Unterordner des Vorschlags, ein Klick verschiebt dorthin
        if self._is_suggestion and not self._neu:
            self._unterordner_menue(menu)

        # Issue #273: Vorschlag links im Programm oeffnen, Wortlaut wie im Ordnerbaum.
        # Gleicher Weg wie der Doppelklick (nicht bei einem Ordner, den es noch nicht gibt).
        if self._is_suggestion and not self._neu:
            goto_action = menu.addAction(tr("📁 Ordner links öffnen"))
            goto_action.triggered.connect(lambda: self.double_clicked.emit(self.folder_path))
            # Issue #427: der Ordnerbaum darunter springt hin und klappt den Ordner auf
            tree_action = menu.addAction(tr("🌳 Im Baum zeigen"))
            tree_action.triggered.connect(lambda: self.show_in_tree_requested.emit(self.folder_path))

        # Im Dateimanager öffnen (nicht bei einem Ordner, den es noch nicht gibt)
        if not self._neu:
            from src.utils.platform_paths import file_manager_name
            open_action = menu.addAction(tr("Im {0} öffnen").format(file_manager_name()))
            open_action.triggered.connect(lambda: self._open_in_explorer())

        # Issue #154: Pfad in die Zwischenablage
        from src.gui.pfad_aktionen import PFAD_KOPIEREN_TEXT
        copy_action = menu.addAction(PFAD_KOPIEREN_TEXT)
        copy_action.triggered.connect(self._copy_path)

        # Aus Liste entfernen - nur fuer echte Zielordner-Kacheln. Auf den
        # gruenen Vorschlagskacheln war der Eintrag wirkungslos (Signal nie
        # verbunden) und inhaltlich falsch: Vorschlaege sind meist Unterordner,
        # keine Eintraege der Zielliste.
        if not self._is_suggestion:
            menu.addSeparator()
            remove_action = menu.addAction(tr("Aus Zielliste entfernen"))
            remove_action.triggered.connect(lambda: self.remove_requested.emit(self.folder_path))

        return menu

    def _unterordner_menue(self, menu: QMenu) -> QMenu:
        """Untermenue "Unterordner" (Issue #344): je Unterordner ein Eintrag, unten "Neuer Unterordner…".

        Die Eintraege der Unterordner sind nur aktiv, wenn links etwas ausgewaehlt ist;
        einen neuen Unterordner anlegen geht immer (die Auswahl wandert dann mit hinein).
        """
        sub = menu.addMenu(tr("📂 Unterordner"))
        auswahl = list(self.auswahl_pruefer() or []) if self.auswahl_pruefer else []
        namen = unterordner(self.folder_path)
        for name in namen:
            ziel = self.folder_path / name
            aktion = sub.addAction(name.replace("&", "&&"))  # "&" ist sonst ein Tastenkuerzel
            aktion.setEnabled(bool(auswahl))
            aktion.triggered.connect(lambda _=False, p=ziel: self.move_to_subfolder_requested.emit(p))
        if not namen:
            sub.addAction(tr("(keine Unterordner)")).setEnabled(False)
        sub.addSeparator()
        neu = sub.addAction(tr("➕ Neuer Unterordner…"))
        neu.triggered.connect(lambda: self.new_subfolder_requested.emit(self.folder_path))
        return sub

    def _open_in_explorer(self):
        """Öffnet den Ordner im Dateimanager des Systems."""
        from src.utils.platform_paths import open_with_default_app

        open_with_default_app(self.folder_path)

    def _copy_path(self):
        """Legt den Ordnerpfad in die Zwischenablage (Issue #154)."""
        from src.gui.pfad_aktionen import pfad_kopieren

        pfad_kopieren(self.folder_path)

    # Drag & Drop Unterstützung
    def dragEnterEvent(self, event: QDragEnterEvent):
        """Behandelt das Eintreten eines Drag-Objekts."""
        if event.mimeData().hasUrls():
            # Prüfen ob es PDF-Dateien sind
            for url in event.mimeData().urls():
                if ist_sortierbar(url.toLocalFile()):
                    drop_aktion_setzen(event)
                    stil(self,
                        "FolderWidget { background-color: $ablegen_flaeche; border: 3px solid $ablegen_rand; border-radius: 8px; }"
                    )
                    return
        event.ignore()

    def dragMoveEvent(self, event):
        """Strg waehrend des Ziehens: Cursor zeigt die Kopieraktion (Issue #179)."""
        drop_aktion_setzen(event)

    def dragLeaveEvent(self, event):
        """Behandelt das Verlassen eines Drag-Objekts."""
        self._update_style()

    def dropEvent(self, event: QDropEvent):
        """Behandelt das Ablegen von Dateien."""
        self._update_style()

        if event.mimeData().hasUrls():
            dateien = [Path(url.toLocalFile()) for url in event.mimeData().urls()]
            dateien = [d for d in dateien if ist_sortierbar(d)]
            if drop_aktion_setzen(event):
                if dateien:
                    self.pdf_copy_dropped.emit(dateien, self.folder_path)
            else:
                for file_path in dateien:
                    self.pdf_dropped.emit(file_path, self.folder_path)
