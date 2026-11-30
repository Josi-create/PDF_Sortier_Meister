"""Steuerauswertung: Schreibweise der Betraege in Tabelle und CSV-Datei (#366)."""
import csv
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QFileDialog, QMessageBox

from src import i18n
from src.utils.database import Database
from tests.conftest import patch_singletons


def _beleg(db: Database, name: str, **metadata) -> None:
    db.add_sorting_entry(
        original_filename=name,
        original_path=f"/eingang/{name}",
        target_folder="/ziel",
        target_folder_name="ziel",
        metadata=metadata,
    )


@pytest.fixture
def db(tmp_path, monkeypatch):
    datenbank = Database(tmp_path / "test.db")
    patch_singletons(monkeypatch, {"get_database": lambda: datenbank})
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    yield datenbank
    i18n.set_language("de")


def _dialog(qtbot):
    from src.gui.steuerauswertung_dialog import SteuerauswertungDialog

    dialog = SteuerauswertungDialog()
    qtbot.addWidget(dialog)
    return dialog


def _spalte(dialog, titel: str) -> int:
    for spalte in range(dialog.table.columnCount()):
        if dialog.table.horizontalHeaderItem(spalte).text() == titel:
            return spalte
    raise AssertionError(f"Spalte {titel!r} fehlt")


def _export(dialog, monkeypatch, ziel: Path) -> list[dict]:
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *a, **k: (str(ziel), "")
    )
    dialog._export_csv()
    with open(ziel, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def test_deutsch_betraege_mit_komma_in_tabelle_und_csv(qtbot, db, monkeypatch, tmp_path):
    i18n.set_language("de")
    _beleg(db, "a.pdf", steuerjahr="2025", subject="Handwerker",
           betrag_brutto="1190,00", betrag_netto="1000.00", steuerlich_absetzbar="ja")
    dialog = _dialog(qtbot)

    assert dialog.table.item(0, _spalte(dialog, "Summe Brutto")).text() == "1190,00"

    zeilen = _export(dialog, monkeypatch, tmp_path / "Prüfung Übersicht.csv")
    assert zeilen == [{
        "Steuerjahr": "2025", "Kategorie": "Handwerker", "Anzahl": "1",
        "Summe Brutto": "1190,00", "Summe Netto": "1000,00",
        "Summe absetzbar": "1190,00",
    }]


def test_englisch_betraege_bleiben_mit_punkt(qtbot, db, monkeypatch, tmp_path):
    i18n.set_language("en")
    _beleg(db, "a.pdf", steuerjahr="2025", subject="Handwerker",
           betrag_brutto="12,34", steuerlich_absetzbar="ja")
    dialog = _dialog(qtbot)

    assert dialog.table.item(0, _spalte(dialog, "Gross total")).text() == "12.34"
    zeilen = _export(dialog, monkeypatch, tmp_path / "report.csv")
    assert zeilen[0]["Gross total"] == "12.34"
    assert zeilen[0]["Net total"] == "0.00"


def test_leere_auswertung_sperrt_den_export(qtbot, db):
    i18n.set_language("de")
    dialog = _dialog(qtbot)

    assert dialog.table.rowCount() == 0
    assert not dialog.export_btn.isEnabled()
