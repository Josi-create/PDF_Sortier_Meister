"""Gelernte Einheiten (Verbrauchsstellen) ansehen und loeschen (Issue #313).

Seit #257 merkt sich das Programm beim Ablegen, in welchem Ordner Dokumente
einer Einheit (Wohnung, Zaehler, Vertragskonto) liegen. Dieser Dialog zeigt
die gelernten Zuordnungen und laesst einzelne wieder loeschen - etwa wenn ein
Dokument versehentlich im falschen Ordner gelandet ist.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from src.gui.farben import stil
from src.i18n import tr


class EinheitenDialog(QDialog):
    """Liste der gelernten Zuordnungen Einheit -> Ordner mit "Löschen" je Zeile."""

    SPALTE_EINHEIT, SPALTE_KENNUNG, SPALTE_ORDNER, SPALTE_ANZAHL, SPALTE_LOESCHEN = range(5)

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle(tr("Gelernte Einheiten"))
        self.setMinimumSize(820, 420)
        self._zeilen: list[dict] = []
        self._setup_ui()
        self.laden()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        hinweis = QLabel(tr(
            "Beim Ablegen merkt sich das Programm, in welchem Ordner Dokumente einer Einheit "
            "(Wohnung, Zähler, Vertragskonto) liegen, und schlägt ihn beim nächsten Dokument "
            "derselben Einheit oben vor. Stimmt eine Zeile nicht, löschen Sie sie hier. "
            "Dokumente und Ordner bleiben dabei unverändert."
        ))
        hinweis.setWordWrap(True)
        stil(hinweis, "color: $grau_66; padding: 2px;")
        layout.addWidget(hinweis)

        spalten = [tr("Einheit"), tr("Zähler / Vertragskonto"), tr("Ordner"), tr("Abgelegt"), ""]
        self.table = QTableWidget()
        self.table.setColumnCount(len(spalten))
        self.table.setHorizontalHeaderLabels(spalten)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)  # lange Pfade: Anfang und Ende lesbar
        self.table.verticalHeader().setVisible(False)
        kopf = self.table.horizontalHeader()
        kopf.setSectionResizeMode(self.SPALTE_ORDNER, QHeaderView.ResizeMode.Stretch)
        for spalte in (self.SPALTE_KENNUNG, self.SPALTE_ANZAHL, self.SPALTE_LOESCHEN):
            kopf.setSectionResizeMode(spalte, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setColumnWidth(self.SPALTE_EINHEIT, 220)
        self.table.horizontalHeaderItem(self.SPALTE_ANZAHL).setToolTip(
            tr("So viele Dokumente dieser Einheit wurden in diesen Ordner abgelegt"))
        layout.addWidget(self.table)

        self.leer_label = QLabel(tr(
            "Noch nichts gelernt. Eine Zeile entsteht, sobald Sie ein Dokument ablegen, "
            "bei dem das Feld „Einheit“ gefüllt ist."
        ))
        self.leer_label.setWordWrap(True)
        stil(self.leer_label, "color: $grau_66; padding: 12px;")
        layout.addWidget(self.leer_label)

        knopfzeile = QHBoxLayout()
        knopfzeile.addStretch()
        schliessen = QPushButton(tr("Schliessen"))
        schliessen.clicked.connect(self.accept)
        knopfzeile.addWidget(schliessen)
        layout.addLayout(knopfzeile)

    def laden(self):
        """Liest die Zuordnungen neu aus der Datenbank und fuellt die Tabelle."""
        try:
            self._zeilen = self.db.get_einheit_zuordnungen()
        except Exception as e:
            self._zeilen = []
            QMessageBox.warning(self, tr("Fehler"), tr("Daten konnten nicht geladen werden:\n{e}").format(e=e))

        self.table.setRowCount(len(self._zeilen))
        for zeile, z in enumerate(self._zeilen):
            ordner = str(z.get("target_folder") or "")
            werte = {
                self.SPALTE_EINHEIT: z.get("einheit") or tr("(ohne Bezeichnung)"),
                self.SPALTE_KENNUNG: z.get("kennung") or "",
                self.SPALTE_ORDNER: ordner,
                self.SPALTE_ANZAHL: str(z.get("usage_count") or 0),
            }
            for spalte, text in werte.items():
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                self.table.setItem(zeile, spalte, item)

            knopf = QPushButton(tr("Löschen"))
            knopf.setToolTip(tr("Diese Zuordnung vergessen - Dokumente und Ordner bleiben unverändert"))
            knopf.clicked.connect(lambda _=False, eintrag=z: self.loeschen(eintrag))
            self.table.setCellWidget(zeile, self.SPALTE_LOESCHEN, knopf)

        leer = not self._zeilen
        self.table.setVisible(not leer)
        self.leer_label.setVisible(leer)

    def loeschen(self, eintrag: dict) -> bool:
        """Loescht eine Zuordnung nach Rueckfrage; True, wenn sie geloescht wurde."""
        name = eintrag.get("einheit") or eintrag.get("kennung") or ""
        antwort = QMessageBox.question(
            self,
            tr("Zuordnung löschen"),
            tr("Die gelernte Zuordnung löschen?\n\nEinheit: {einheit}\nOrdner: {ordner}\n\n"
               "Der Ordner wird für diese Einheit nicht mehr vorgeschlagen. "
               "Dokumente und Ordner bleiben unverändert.").format(
                einheit=name, ordner=eintrag.get("target_folder") or ""),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if antwort != QMessageBox.StandardButton.Yes:
            return False
        try:
            geloescht = self.db.delete_einheit_zuordnung(eintrag.get("id"))
        except Exception as e:
            QMessageBox.warning(self, tr("Fehler"), tr("Die Zuordnung konnte nicht gelöscht werden:\n{e}").format(e=e))
            return False
        self.laden()
        return geloescht
