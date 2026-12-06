"""
Steuerauswertungs-Dialog fuer PDF Sortier Meister (Phase 18).

Zeigt eine Tabelle mit Jahressummen (Brutto, Netto, absetzbar, teilweise absetzbar)
aufgeschluesselt nach Kategorie. Ermoeglicht CSV-Export.
"""

import csv
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QLabel,
    QFileDialog,
    QMessageBox,
    QHeaderView,
)
from src.gui.farben import stil
from src.i18n import current_language, tr


def betrag_text(wert) -> str:
    """Betrag mit zwei Nachkommastellen in der Schreibweise der Oberflaeche.

    Deutsch mit Komma (``1190,00``), damit ein deutsches Excel die Spalten der
    CSV-Datei als Zahlen liest (#366); Englisch mit Punkt. Ohne Tausenderpunkt,
    sonst wird aus der Zahl beim Einlesen wieder Text.
    """
    text = f"{float(wert or 0.0):.2f}"
    if current_language() == "en":
        return text
    return text.replace(".", ",")


def _zweizeilig(titel: str, ab: int = 12) -> str:
    """Ueberschrift ab ``ab`` Zeichen am letzten Leerzeichen umbrechen (sprachunabhaengig)."""
    if len(titel) < ab or " " not in titel:
        return titel
    vorne, _, hinten = titel.rpartition(" ")
    return f"{vorne}\n{hinten}"


class SteuerauswertungDialog(QDialog):
    """Dialog zur Steuerauswertung: Jahressummen nach Kategorie."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Steuerauswertung"))
        self.setMinimumSize(750, 450)
        self._data: list[dict] = []
        self._setup_ui()
        self._load_data()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        header = QLabel(tr("Steuerauswertung nach Jahr und Kategorie"))
        header.setStyleSheet("font-size: 14px; font-weight: bold; padding: 4px;")
        layout.addWidget(header)

        hint = QLabel(
            tr("Grundlage: alle sortierten Dokumente mit gespeichertem Steuerjahr. "
            "Beträge in EUR.")
        )
        stil(hint, "font-size: 10px; color: $grau_66; padding: 2px;")
        layout.addWidget(hint)

        columns = [
            tr("Steuerjahr"),
            tr("Kategorie"),
            tr("Anzahl"),
            tr("Summe Brutto"),
            tr("Summe Netto"),
            tr("Summe absetzbar"),
            tr("Summe teilweise absetzbar"),
        ]
        self.table = QTableWidget()
        self.table.setColumnCount(len(columns))
        # Issue #533: lange Ueberschriften zweizeilig („Summe teilweise\nabsetzbar“), damit die
        # Spalten auch mit breiterer Schrift (Windows) ohne Abschneiden ins Fenster passen
        self.table.setHorizontalHeaderLabels([_zweizeilig(c) for c in columns])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        kopf = self.table.horizontalHeader()
        # Issue #533: Zahlenspalten so breit wie ihre Ueberschrift bzw. ihr Inhalt,
        # damit z. B. „Summe teilweise absetzbar“ nicht abgeschnitten wird
        for spalte in range(len(columns)):
            kopf.setSectionResizeMode(spalte, QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeaderItem(6).setToolTip(tr(
            "Bruttobetrag der Belege, die als „teilweise“ absetzbar markiert sind. "
            "Den Anteil kennt das Programm nicht, deshalb stehen sie nicht in „Summe absetzbar“."
        ))
        layout.addWidget(self.table)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.refresh_btn = QPushButton(tr("Aktualisieren"))
        self.refresh_btn.clicked.connect(self._load_data)
        btn_row.addWidget(self.refresh_btn)

        self.export_btn = QPushButton(tr("Als CSV exportieren"))
        stil(self.export_btn,
            "QPushButton { background-color: $knopf_blau; color: $weiss_schrift; "
            "padding: 4px 12px; border: none; border-radius: 3px; }"
            "QPushButton:hover { background-color: $knopf_blau_hover; }"
            "QPushButton:disabled { background-color: $grau_bd; }"
        )
        self.export_btn.clicked.connect(self._export_csv)
        btn_row.addWidget(self.export_btn)

        close_btn = QPushButton(tr("Schließen"))
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        layout.addLayout(btn_row)

    def _load_data(self):
        """Laedt die Auswertungsdaten aus der Datenbank."""
        try:
            from src.utils.database import get_database
            self._data = get_database().get_steuerauswertung()
        except Exception as e:
            QMessageBox.warning(self, tr("Fehler"), tr("Daten konnten nicht geladen werden:\n{e}").format(e=e))
            self._data = []

        self._fill_table()

    def _fill_table(self):
        """Befuellt die Tabelle mit den geladenen Daten."""
        self.table.setRowCount(len(self._data))
        for row, rec in enumerate(self._data):
            def item(text: str, align=Qt.AlignmentFlag.AlignLeft) -> QTableWidgetItem:
                it = QTableWidgetItem(text)
                it.setTextAlignment(align | Qt.AlignmentFlag.AlignVCenter)
                return it

            right = Qt.AlignmentFlag.AlignRight
            self.table.setItem(row, 0, item(rec.get("steuerjahr", "")))
            self.table.setItem(row, 1, item(rec.get("kategorie", "")))
            self.table.setItem(row, 2, item(str(rec.get("anzahl", 0)), right))
            self.table.setItem(
                row, 3, item(betrag_text(rec.get("summe_brutto")), right)
            )
            self.table.setItem(
                row, 4, item(betrag_text(rec.get("summe_netto")), right)
            )
            self.table.setItem(
                row, 5, item(betrag_text(rec.get("summe_absetzbar")), right)
            )
            self.table.setItem(
                row, 6, item(betrag_text(rec.get("summe_teilweise")), right)
            )

        self.export_btn.setEnabled(bool(self._data))

    def _export_csv(self):
        """Exportiert die Tabelle als CSV-Datei."""
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("CSV exportieren"),
            str(Path.home() / "Steuerauswertung.csv"),
            tr("CSV-Dateien (*.csv)"),
        )
        if not path:
            return

        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow([
                    tr("Steuerjahr"), tr("Kategorie"), tr("Anzahl"),
                    tr("Summe Brutto"), tr("Summe Netto"), tr("Summe absetzbar"),
                    tr("Summe teilweise absetzbar"),
                ])
                for rec in self._data:
                    writer.writerow([
                        rec.get("steuerjahr", ""),
                        rec.get("kategorie", ""),
                        rec.get("anzahl", 0),
                        betrag_text(rec.get("summe_brutto")),
                        betrag_text(rec.get("summe_netto")),
                        betrag_text(rec.get("summe_absetzbar")),
                        betrag_text(rec.get("summe_teilweise")),
                    ])
            QMessageBox.information(
                self, tr("Export erfolgreich"), tr("Datei gespeichert:\n{path}").format(path=path)
            )
        except Exception as e:
            QMessageBox.critical(self, tr("Exportfehler"), tr("Fehler beim Speichern:\n{e}").format(e=e))
