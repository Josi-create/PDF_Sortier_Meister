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
    QCheckBox,
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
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
    """Rueckfrage mit der Liste alt -> neu; ``wahl`` ist danach UMBENENNEN, NUR_VERSCHIEBEN oder None.

    Mit ``standort`` (Issue #593, ``{"vorschlag": str, "liste": [str]}``) steht unter der Liste
    "Standort des Originals für alle setzen"; nach dem Schliessen steht in ``standort["wert"]``
    der eingegebene Standort oder None (nicht gesetzt bzw. abgebrochen).
    """

    def __init__(self, titel: str, text: str, zeilen: list[tuple[str, Optional[str]]],
                 ja_text: str, nur_text: Optional[str] = None, parent=None,
                 standort: Optional[dict] = None):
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

        self._standort = standort
        self.standort_check: Optional[QCheckBox] = None
        self.standort_edit: Optional[QLineEdit] = None
        self.standort_ohne_label: Optional[QLabel] = None
        if standort is not None:
            standort["wert"] = None
            zeile = QHBoxLayout()
            self.standort_check = QCheckBox(tr("Standort des Originals für alle setzen:"))
            self.standort_check.setToolTip(tr(
                "Wo die Papier-Originale dieser Dokumente liegen, z. B. „Ordner 7, Keller“. Wird an "
                "jedem Dokument notiert, auch bei „Nur verschieben“; die Suche kann danach filtern."))
            self.standort_edit = QLineEdit(str(standort.get("vorschlag") or ""))
            self.standort_edit.setPlaceholderText(tr("z. B. Ordner 7, Keller"))
            vorschlaege = QCompleter(list(standort.get("liste") or []), self.standort_edit)
            vorschlaege.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            vorschlaege.setFilterMode(Qt.MatchFlag.MatchContains)
            self.standort_edit.setCompleter(vorschlaege)
            # Wer etwas eintippt, will den Standort setzen
            self.standort_edit.textEdited.connect(lambda t: self.standort_check.setChecked(bool(t.strip())))
            zeile.addWidget(self.standort_check)
            zeile.addWidget(self.standort_edit, 1)
            layout.addLayout(zeile)
            ohne = int(standort.get("ohne") or 0)
            if ohne:  # Issue #624: nicht still auslassen
                self.standort_ohne_label = QLabel(tr(
                    "{anzahl} Datei(en) (Word, Excel, Bilder …) bekommen keinen Standort.").format(anzahl=ohne))
                self.standort_ohne_label.setWordWrap(True)
                layout.addWidget(self.standort_ohne_label)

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
        if self._standort is not None and self.standort_check.isChecked():
            self._standort["wert"] = " ".join(self.standort_edit.text().split()) or None
        self.accept()


def frage(parent, titel: str, text: str, zeilen: list[tuple[str, Optional[str]]],
          ja_text: str, nur_text: Optional[str], standort: Optional[dict] = None) -> Optional[str]:
    """Zeigt den :class:`StapelDialog` modal und gibt die Wahl zurueck (None = Abbrechen).

    ``standort`` siehe :class:`StapelDialog` (Issue #593); der Standort steht danach in ``standort["wert"]``.
    """
    dialog = StapelDialog(titel, text, zeilen, ja_text, nur_text, parent, standort=standort)
    dialog.exec()
    wahl = dialog.wahl
    dialog.deleteLater()
    return wahl


class AuswahlDialog(QDialog):
    """Uebersicht "Sichere Vorschläge ablegen" (Issue #591): Datei, neuer Name, Zielordner, je Zeile abwaehlbar.

    ``gewaehlt`` ist danach die Liste der angehakten Zeilennummern, bei Abbrechen None.
    """

    def __init__(self, titel: str, text: str, zeilen: list[tuple[str, Optional[str], str]],
                 ja_text: str, parent=None, *, hinweise=None, gesperrt=()):
        super().__init__(parent)
        self.setWindowTitle(titel)
        self.gewaehlt: Optional[list[int]] = None

        layout = QVBoxLayout(self)
        label = QLabel(text)
        label.setWordWrap(True)
        layout.addWidget(label)

        self.liste = QTreeWidget()
        spalten = [tr("Datei"), tr("Neuer Name"), tr("Zielordner")]
        if hinweise is not None:
            spalten.append(tr("Hinweis"))
        self.liste.setHeaderLabels(spalten)
        self.liste.setRootIsDecorated(False)
        self.liste.setUniformRowHeights(True)
        grau = self.palette().color(QPalette.ColorRole.PlaceholderText)
        for i, (alt, neu, ordner) in enumerate(zeilen):
            hinweis = hinweise[i] if hinweise is not None else ""
            item = QTreeWidgetItem([alt, neu or NAME_BLEIBT, ordner])
            if hinweise is not None:
                item.setText(3, hinweis)
                item.setToolTip(3, hinweis)
            if i in gesperrt:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            else:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(0, Qt.CheckState.Unchecked if hinweis else Qt.CheckState.Checked)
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
        self._knopf_pruefen()
        if hinweise is not None:
            self.liste.setColumnWidth(2, 280)
        self.resize(1100 if hinweise is not None else 900, min(600, 170 + zeilen_hoehe * max(len(zeilen), 2)))

    def angehakt(self) -> list[int]:
        return [i for i in range(self.liste.topLevelItemCount())
                if self.liste.topLevelItem(i).checkState(0) == Qt.CheckState.Checked]

    def _knopf_pruefen(self):
        self.ja_knopf.setEnabled(bool(self.angehakt()))

    def _ablegen(self):
        self.gewaehlt = self.angehakt()
        self.accept()


def auswahl(parent, titel: str, text: str, zeilen: list[tuple[str, Optional[str], str]],
            ja_text: str, **optionen) -> Optional[list[int]]:
    """Zeigt den :class:`AuswahlDialog` modal; Rueckgabe: angehakte Zeilen (None = Abbrechen)."""
    dialog = AuswahlDialog(titel, text, zeilen, ja_text, parent, **optionen)
    dialog.exec()
    gewaehlt = dialog.gewaehlt
    dialog.deleteLater()
    return gewaehlt
