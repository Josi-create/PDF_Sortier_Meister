"""Schreibgeschützte Liste der durch PDFSM entfernten Dateien."""
import sqlite3
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
    QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from src.core.papierkorb_verlauf import eintraege, vorhanden
from src.i18n import tr


class PapierkorbVerlauf(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(tr("Papierkorb-Verlauf"))
        self.resize(880, 480)
        layout = QVBoxLayout(self)
        hinweis = QLabel(tr("Nur von PDFSM seit Einführung des Verlaufs entfernte Dateien. "
                            "Der Filter ändert die Aufbewahrungsdauer im Systempapierkorb nicht."))
        hinweis.setWordWrap(True)
        layout.addWidget(hinweis)
        leiste = QHBoxLayout()
        layout.addLayout(leiste)
        self.tage = QSpinBox()
        self.tage.setRange(0, 365)
        self.tage.setSpecialValueText(tr("Alle"))
        self.tage.setValue(30)
        self.tage.setKeyboardTracking(False)
        label = QLabel(tr("Letzte Tage (0 für alle)"))
        label.setBuddy(self.tage)
        leiste.addWidget(label)
        leiste.addWidget(self.tage)
        leiste.addStretch()
        neu = QPushButton(tr("Aktualisieren"))
        leiste.addWidget(neu)
        self.tabelle = QTableWidget(0, 4)
        self.tabelle.setHorizontalHeaderLabels([
            tr("Entfernt am"), tr("Dateiname"), tr("Ursprünglicher Ordner"), tr("Status"),
        ])
        self.tabelle.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        layout.addWidget(self.tabelle)
        self.meldung = QLabel()
        layout.addWidget(self.meldung)
        knoepfe = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        knoepfe.rejected.connect(self.reject)
        layout.addWidget(knoepfe)
        self.tage.valueChanged.connect(self.laden)
        neu.clicked.connect(self.laden)
        self.laden()

    def laden(self):
        self.tabelle.setRowCount(0)
        try:
            daten = eintraege(self.tage.value())
        except (OSError, sqlite3.Error):
            self.meldung.setText(tr("Der Verlauf konnte nicht gelesen werden."))
            return
        self.meldung.setText("" if daten else tr("Keine Einträge für diesen Zeitraum."))
        status = {True: tr("Im Papierkorb"), False: tr("Nicht mehr im Papierkorb"),
                  None: tr("Status unbekannt")}
        self.tabelle.setRowCount(len(daten))
        for zeile, (zeit, original, ziel, kennung) in enumerate(daten):
            pfad = Path(original)
            werte = (datetime.fromtimestamp(zeit).isoformat(" ", timespec="seconds"), pfad.name,
                     str(pfad.parent), status[vorhanden(ziel, kennung)])
            for spalte, wert in enumerate(werte):
                self.tabelle.setItem(zeile, spalte, QTableWidgetItem(wert))
        self.tabelle.resizeColumnsToContents()
