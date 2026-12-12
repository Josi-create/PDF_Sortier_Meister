"""
Rueckfrage der Stapel-Ablage (Issue #218): Liste alt -> neu vor dem Verschieben
bzw. Umbenennen mehrerer Dateien.

Eigenes, schlankes Modul (nur PyQt): ``tests/conftest.py`` ersetzt :func:`frage`
in jedem Test, ohne dafuer Detail-Panel und Vorschau laden zu muessen.

GPL-3.0-or-later - Copyright (c) 2026
"""

from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPalette
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)
from src.i18n import tr

# Antworten der Rueckfrage
UMBENENNEN = "umbenennen"  # mit neuen Namen (und Metadaten)
NUR_VERSCHIEBEN = "nur_verschieben"  # wie bisher: Namen bleiben, keine Metadaten

NAME_BLEIBT = tr("(Name bleibt)")


class StapelDialog(QDialog):
    """Rueckfrage mit der Liste alt -> neu; ``wahl`` ist danach UMBENENNEN, NUR_VERSCHIEBEN oder None."""

    def __init__(self, titel: str, text: str, zeilen: list[tuple[str, Optional[str]]],
                 ja_text: str, nur_text: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titel)
        self.wahl: Optional[str] = None

        layout = QVBoxLayout(self)
        label = QLabel(text)
        label.setWordWrap(True)
        layout.addWidget(label)

        self.liste = QTreeWidget()
        self.liste.setHeaderLabels([tr("Bisher"), tr("Neu")])
        self.liste.setRootIsDecorated(False)
        self.liste.setUniformRowHeights(True)
        self.liste.setSelectionMode(QTreeWidget.SelectionMode.NoSelection)
        self.liste.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        grau = self.palette().color(QPalette.ColorRole.PlaceholderText)
        for alt, neu in zeilen:
            item = QTreeWidgetItem([alt, neu or NAME_BLEIBT])
            item.setToolTip(0, alt)
            item.setToolTip(1, neu or alt)
            if not neu:
                item.setForeground(1, grau)
            self.liste.addTopLevelItem(item)
        kopf = self.liste.header()
        kopf.setStretchLastSection(True)
        kopf.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.liste.resizeColumnToContents(0)
        self.liste.setColumnWidth(0, min(self.liste.columnWidth(0) + 16, 320))
        layout.addWidget(self.liste)

        knoepfe = QDialogButtonBox()
        self.ja_knopf = knoepfe.addButton(ja_text, QDialogButtonBox.ButtonRole.AcceptRole)
        self.ja_knopf.setDefault(True)
        self.ja_knopf.clicked.connect(lambda: self._waehle(UMBENENNEN))
        self.nur_knopf = None
        if nur_text:
            self.nur_knopf = knoepfe.addButton(nur_text, QDialogButtonBox.ButtonRole.ActionRole)
            # Issue #556: sagen, was "Nur verschieben" behaelt
            self.nur_knopf.setToolTip(tr(
                "Die Dateien behalten ihre Namen. Erkanntes wie Steuerjahr, Betrag und Kategorie "
                "kommt trotzdem in die Steuerauswertung und die Suche; am Dokument selbst wird nichts "
                "notiert."))
            self.nur_knopf.clicked.connect(lambda: self._waehle(NUR_VERSCHIEBEN))
        knoepfe.addButton(tr("Abbrechen"), QDialogButtonBox.ButtonRole.RejectRole)
        knoepfe.rejected.connect(self.reject)
        layout.addWidget(knoepfe)

        zeilen_hoehe = max(self.liste.sizeHintForRow(0), 20) if zeilen else 20
        self.resize(760, min(560, 170 + zeilen_hoehe * max(len(zeilen), 2)))

    def _waehle(self, wahl: str):
        self.wahl = wahl
        self.accept()


def frage(parent, titel: str, text: str, zeilen: list[tuple[str, Optional[str]]],
          ja_text: str, nur_text: Optional[str]) -> Optional[str]:
    """Zeigt den :class:`StapelDialog` modal und gibt die Wahl zurueck (None = Abbrechen)."""
    dialog = StapelDialog(titel, text, zeilen, ja_text, nur_text, parent)
    dialog.exec()
    wahl = dialog.wahl
    dialog.deleteLater()
    return wahl


class AuswahlDialog(QDialog):
    """Uebersicht "Sichere Vorschläge ablegen" (Issue #591): Datei, neuer Name, Zielordner, je Zeile abwaehlbar.

    ``gewaehlt`` ist danach die Liste der angehakten Zeilennummern, bei Abbrechen None.
    """

    def __init__(self, titel: str, text: str, zeilen: list[tuple[str, Optional[str], str]],
                 ja_text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titel)
        self.gewaehlt: Optional[list[int]] = None

        layout = QVBoxLayout(self)
        label = QLabel(text)
        label.setWordWrap(True)
        layout.addWidget(label)

        self.liste = QTreeWidget()
        self.liste.setHeaderLabels([tr("Datei"), tr("Neuer Name"), tr("Zielordner")])
        self.liste.setRootIsDecorated(False)
        self.liste.setUniformRowHeights(True)
        grau = self.palette().color(QPalette.ColorRole.PlaceholderText)
        for alt, neu, ordner in zeilen:
            item = QTreeWidgetItem([alt, neu or NAME_BLEIBT, ordner])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Checked)
            item.setToolTip(0, alt)
            item.setToolTip(1, neu or alt)
            item.setToolTip(2, ordner)
            if not neu:
                item.setForeground(1, grau)
            self.liste.addTopLevelItem(item)
        kopf = self.liste.header()
        kopf.setStretchLastSection(True)
        for spalte in (0, 1):
            kopf.setSectionResizeMode(spalte, QHeaderView.ResizeMode.Interactive)
            self.liste.resizeColumnToContents(spalte)
            self.liste.setColumnWidth(spalte, min(self.liste.columnWidth(spalte) + 16, 300))
        self.liste.itemChanged.connect(lambda *_: self._knopf_pruefen())
        layout.addWidget(self.liste)

        knoepfe = QDialogButtonBox()
        self.ja_knopf = knoepfe.addButton(ja_text, QDialogButtonBox.ButtonRole.AcceptRole)
        self.ja_knopf.setDefault(True)
        self.ja_knopf.clicked.connect(self._ablegen)
        knoepfe.addButton(tr("Abbrechen"), QDialogButtonBox.ButtonRole.RejectRole)
        knoepfe.rejected.connect(self.reject)
        layout.addWidget(knoepfe)

        zeilen_hoehe = max(self.liste.sizeHintForRow(0), 20) if zeilen else 20
        self.resize(900, min(600, 170 + zeilen_hoehe * max(len(zeilen), 2)))

    def angehakt(self) -> list[int]:
        return [i for i in range(self.liste.topLevelItemCount())
                if self.liste.topLevelItem(i).checkState(0) == Qt.CheckState.Checked]

    def _knopf_pruefen(self):
        self.ja_knopf.setEnabled(bool(self.angehakt()))

    def _ablegen(self):
        self.gewaehlt = self.angehakt()
        self.accept()


def auswahl(parent, titel: str, text: str, zeilen: list[tuple[str, Optional[str], str]],
            ja_text: str) -> Optional[list[int]]:
    """Zeigt den :class:`AuswahlDialog` modal; Rueckgabe: angehakte Zeilen (None = Abbrechen)."""
    dialog = AuswahlDialog(titel, text, zeilen, ja_text, parent)
    dialog.exec()
    gewaehlt = dialog.gewaehlt
    dialog.deleteLater()
    return gewaehlt
