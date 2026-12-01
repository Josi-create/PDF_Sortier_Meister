"""Gelernte Einheiten ansehen und loeschen (Issue #313).

Der Dialog bekommt seine Datenbank uebergeben (tmp-Datei), der Test des Menues nutzt die
Fixtures aus tests/test_auto_next_after_move_gui.py (tmp-Config ueber patch_singletons).
Anschriften, Zaehlernummern und Ordner sind erfunden.
"""
from __future__ import annotations

import pytest
from PyQt6.QtWidgets import QMessageBox, QPushButton

from src.core import einheiten
from src.gui import einheiten_dialog as ed
from src.utils.database import Database
from tests.test_auto_next_after_move_gui import (  # noqa: F401 - Fixtures
    fresh_singletons,
    main_window,
)


@pytest.fixture
def db(tmp_path):
    return Database(db_path=str(tmp_path / "einheiten.db"))


@pytest.fixture
def antwort(monkeypatch):
    """Rueckfrage "Zuordnung löschen?" ohne Fenster beantworten; merkt sich die Fragetexte."""
    stand = {"antwort": QMessageBox.StandardButton.Yes, "fragen": []}

    def frage(_parent, _titel, text, *_a, **_k):
        stand["fragen"].append(text)
        return stand["antwort"]

    monkeypatch.setattr(ed.QMessageBox, "question", frage)
    return stand


def _spalte(dialog, spalte) -> list[str]:
    return [dialog.table.item(z, spalte).text() for z in range(dialog.table.rowCount())]


# --------------------------------------------------------------------------- Datenbank

def test_datenbank_loescht_genau_eine_zuordnung(db, tmp_path):
    whg1, whg2 = tmp_path / "Ablage" / "Whg 1", tmp_path / "Ablage" / "Whg 2"
    db.learn_einheit("Musterweg 5 Whg 1", "", whg1)
    db.learn_einheit("Musterweg 5 Whg 2", "70 4711 22", whg2)
    zeilen = db.get_einheit_zuordnungen()
    ids = {z["einheit"]: z["id"] for z in zeilen}
    assert len(set(ids.values())) == 2

    assert db.delete_einheit_zuordnung(ids["Musterweg 5 Whg 2"]) is True
    assert [z["einheit"] for z in db.get_einheit_zuordnungen()] == ["Musterweg 5 Whg 1"]
    assert db.delete_einheit_zuordnung(ids["Musterweg 5 Whg 2"]) is False     # schon weg
    assert db.delete_einheit_zuordnung(None) is False
    assert len(db.get_einheit_zuordnungen()) == 1


def test_geloeschte_zuordnung_wird_nicht_mehr_vorgeschlagen(db, tmp_path):
    falsch = tmp_path / "Ablage" / "Whg 1" / "Strom"
    falsch.mkdir(parents=True)
    wurzeln = [tmp_path / "Ablage"]
    db.learn_einheit("Musterweg 5 Whg 2", "70471122", falsch)
    md = {"einheit": "Musterweg 5 Whg 2", "einheit_kennung": "70471122"}
    assert einheiten.ordner_vorschlag(md, "", db.get_einheit_zuordnungen(), wurzeln) is not None

    db.delete_einheit_zuordnung(db.get_einheit_zuordnungen()[0]["id"])
    assert einheiten.ordner_vorschlag(md, "", db.get_einheit_zuordnungen(), wurzeln) is None


# --------------------------------------------------------------------------- Dialog

def test_dialog_zeigt_einheit_kennung_ordner_und_anzahl(qtbot, db, tmp_path):
    whg1, whg2 = tmp_path / "Ablage" / "Whg 1", tmp_path / "Ablage" / "Wohnung Süd"
    db.learn_einheit("Musterweg 5 Whg 1", "", whg1)
    db.learn_einheit("Musterweg 5 Whg 2", "70 4711 22", whg2)
    db.learn_einheit("Musterweg 5 Whg 2", "70471122", whg2)                   # dieselbe Zeile, 2x abgelegt
    db.learn_einheit("", "DE-00/4711", whg1)                                  # nur Kennung

    dialog = ed.EinheitenDialog(db)
    qtbot.addWidget(dialog)

    assert dialog.table.rowCount() == 3
    assert not dialog.table.isHidden() and dialog.leer_label.isHidden()
    assert sorted(_spalte(dialog, dialog.SPALTE_EINHEIT)) == [
        "(ohne Bezeichnung)", "Musterweg 5 Whg 1", "Musterweg 5 Whg 2"]
    zeile = _spalte(dialog, dialog.SPALTE_EINHEIT).index("Musterweg 5 Whg 2")
    assert dialog.table.item(zeile, dialog.SPALTE_KENNUNG).text() == "70 4711 22"       # wie im Dokument
    assert dialog.table.item(zeile, dialog.SPALTE_ORDNER).text() == str(whg2)
    assert dialog.table.item(zeile, dialog.SPALTE_ANZAHL).text() == "2"
    for z in range(3):                                                         # "Löschen" in jeder Zeile
        assert isinstance(dialog.table.cellWidget(z, dialog.SPALTE_LOESCHEN), QPushButton)


def test_loeschen_knopf_entfernt_nur_diese_zeile(qtbot, db, tmp_path, antwort):
    db.learn_einheit("Musterweg 5 Whg 1", "", tmp_path / "Whg 1")
    db.learn_einheit("Musterweg 5 Whg 2", "70471122", tmp_path / "Whg 2")
    dialog = ed.EinheitenDialog(db)
    qtbot.addWidget(dialog)
    zeile = _spalte(dialog, dialog.SPALTE_EINHEIT).index("Musterweg 5 Whg 2")

    # "Nein": nichts passiert
    antwort["antwort"] = QMessageBox.StandardButton.No
    dialog.table.cellWidget(zeile, dialog.SPALTE_LOESCHEN).click()
    assert dialog.table.rowCount() == 2 and len(db.get_einheit_zuordnungen()) == 2
    assert "Musterweg 5 Whg 2" in antwort["fragen"][0] and str(tmp_path / "Whg 2") in antwort["fragen"][0]

    antwort["antwort"] = QMessageBox.StandardButton.Yes
    dialog.table.cellWidget(zeile, dialog.SPALTE_LOESCHEN).click()
    assert _spalte(dialog, dialog.SPALTE_EINHEIT) == ["Musterweg 5 Whg 1"]
    assert [z["einheit"] for z in db.get_einheit_zuordnungen()] == ["Musterweg 5 Whg 1"]

    # letzte Zeile weg: statt der leeren Tabelle steht der Hinweis da
    dialog.table.cellWidget(0, dialog.SPALTE_LOESCHEN).click()
    assert dialog.table.rowCount() == 0 and db.get_einheit_zuordnungen() == []
    assert dialog.table.isHidden() and not dialog.leer_label.isHidden()


def test_leere_liste_zeigt_hinweis(qtbot, db):
    dialog = ed.EinheitenDialog(db)
    qtbot.addWidget(dialog)
    assert dialog.table.isHidden() and not dialog.leer_label.isHidden()
    assert "Einheit" in dialog.leer_label.text()


# --------------------------------------------------------------------------- Hauptfenster

def test_menue_extras_oeffnet_die_liste(main_window, monkeypatch, tmp_path):
    main_window.db.learn_einheit("Musterweg 5 Whg 2", "70471122", tmp_path / "Whg 2")
    extras = next(a.menu() for a in main_window.menuBar().actions() if a.text() == "Extras")
    assert main_window.einheiten_action in extras.actions()

    geoeffnet = []

    def exec_statt_fenster(dialog):
        geoeffnet.append(_spalte(dialog, dialog.SPALTE_EINHEIT))
        return 0

    monkeypatch.setattr(ed.EinheitenDialog, "exec", exec_statt_fenster)
    main_window.einheiten_action.trigger()
    assert geoeffnet == [["Musterweg 5 Whg 2"]]
