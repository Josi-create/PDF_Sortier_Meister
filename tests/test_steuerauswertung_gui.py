"""Steuerauswertung: Schreibweise der Betraege (#366), Spalte fuer "teilweise" (#367)."""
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
        if dialog.table.horizontalHeaderItem(spalte).text().replace("\n", " ") == titel:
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
        "Summe absetzbar": "1190,00", "Summe teilweise absetzbar": "0,00",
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


def test_teilweise_absetzbar_steht_in_eigener_spalte(qtbot, db, monkeypatch, tmp_path):
    """#367: "teilweise" zaehlt nicht in "Summe absetzbar", geht aber nicht unter."""
    i18n.set_language("de")
    _beleg(db, "a.pdf", steuerjahr="2026", subject="Versicherung",
           betrag_brutto="480,00", steuerlich_absetzbar="teilweise")
    _beleg(db, "b.pdf", steuerjahr="2026", subject="Versicherung",
           betrag_brutto="100,00", steuerlich_absetzbar="Teilweise ")
    _beleg(db, "c.pdf", steuerjahr="2026", subject="Versicherung",
           betrag_brutto="20,50", steuerlich_absetzbar="ja")
    _beleg(db, "d.pdf", steuerjahr="2026", subject="Versicherung",
           betrag_brutto="7,00", steuerlich_absetzbar="nein")
    _beleg(db, "e.pdf", steuerjahr="2026", subject="Versicherung",
           betrag_brutto="", steuerlich_absetzbar="teilweise")

    (rec,) = db.get_steuerauswertung()
    assert rec["anzahl"] == 5
    assert rec["summe_brutto"] == pytest.approx(607.50)
    assert rec["summe_absetzbar"] == pytest.approx(20.50)
    assert rec["summe_teilweise"] == pytest.approx(580.00)

    dialog = _dialog(qtbot)
    spalte = _spalte(dialog, "Summe teilweise absetzbar")
    assert dialog.table.item(0, spalte).text() == "580,00"
    assert "teilweise" in dialog.table.horizontalHeaderItem(spalte).toolTip()
    assert dialog.table.item(0, _spalte(dialog, "Summe absetzbar")).text() == "20,50"

    zeilen = _export(dialog, monkeypatch, tmp_path / "auswertung.csv")
    assert zeilen[0]["Summe absetzbar"] == "20,50"
    assert zeilen[0]["Summe teilweise absetzbar"] == "580,00"


def test_spalte_teilweise_ist_englisch_uebersetzt(qtbot, db):
    i18n.set_language("en")
    dialog = _dialog(qtbot)

    spalte = _spalte(dialog, "Partly deductible total")
    assert "Deductible total" in dialog.table.horizontalHeaderItem(spalte).toolTip()


def test_ueberschrift_teilweise_absetzbar_nicht_abgeschnitten(qtbot, db):
    """Issue #533: Die Spalte ist bei Standardgroesse so breit wie ihre Ueberschrift."""
    dialog = _dialog(qtbot)
    dialog.resize(dialog.minimumSize())
    dialog.show()
    qtbot.waitExposed(dialog)
    kopf = dialog.table.horizontalHeader()
    spalte = _spalte(dialog, "Summe teilweise absetzbar")
    zeilen = dialog.table.horizontalHeaderItem(spalte).text().splitlines()
    assert zeilen == ["Summe teilweise", "absetzbar"]  # zweizeilig, damit die Spalte schmal bleibt
    breite_text = max(kopf.fontMetrics().horizontalAdvance(z) for z in zeilen)
    assert kopf.sectionSize(spalte) >= breite_text
