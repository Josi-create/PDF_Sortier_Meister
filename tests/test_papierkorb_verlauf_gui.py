"""Papierkorb-Verlauf (#694), ohne den echten Systempapierkorb zu benutzen."""
import sqlite3

import pytest
from PyQt6.QtCore import QFile

from src.core import papierkorb_verlauf as verlauf
from src.core.file_manager import FileManager, PapierkorbNichtVerfuegbar
from src.gui.papierkorb_verlauf import PapierkorbVerlauf


def test_nur_erfolgreiche_aktionen(tmp_path, fresh_config, monkeypatch):
    quelle = tmp_path / "Brief.pdf"
    quelle.touch()
    manager = FileManager()
    monkeypatch.setattr(QFile, "moveToTrash", lambda _: (False, ""))
    with pytest.raises(PapierkorbNichtVerfuegbar):
        manager.delete_file(quelle)
    manager.delete_file(quelle, endgueltig=True)
    assert not verlauf.eintraege(0)
    quelle.touch()
    monkeypatch.setattr(QFile, "moveToTrash", lambda _: (True, ""))
    manager.delete_file(quelle)
    [(zeit, original, ziel, kennung)] = verlauf.eintraege(1)
    assert original == str(quelle)
    assert verlauf.vorhanden(ziel, kennung) is None


def test_verlauf(qapp, tmp_path, fresh_config, monkeypatch):
    quelle = tmp_path / "Büro.docx"
    ziel = tmp_path / "Papierkorbdatei"
    ziel.touch()
    with monkeypatch.context() as m:
        m.setattr(verlauf.time, "time", lambda: 1000)
        verlauf.vermerken(quelle, None)
    verlauf.vermerken(quelle, ziel)
    dialog = PapierkorbVerlauf()
    tabelle = dialog.tabelle
    assert tabelle.rowCount() == 1
    assert tabelle.item(0, 1).text() == quelle.name
    assert tabelle.item(0, 2).text() == str(tmp_path)
    assert tabelle.item(0, 3).text() == "Im Papierkorb"
    dialog.tage.setValue(365)
    assert tabelle.rowCount() == 1
    dialog.tage.setValue(0)
    assert tabelle.rowCount() == 2
    assert tabelle.item(1, 3).text() == "Status unbekannt"
    ziel.rename(quelle)
    dialog.tage.setValue(1)
    assert tabelle.item(0, 3).text() == "Nicht mehr im Papierkorb"
    ziel.touch()
    dialog.laden()
    assert tabelle.item(0, 3).text() == "Nicht mehr im Papierkorb"
    assert quelle.exists() and ziel.exists()
    dialog.close()


def test_protokollfehler_blockiert_nicht(tmp_path, fresh_config, monkeypatch):
    def gesperrt(*args):
        raise sqlite3.OperationalError("gesperrt")

    monkeypatch.setattr(verlauf.sqlite3, "connect", gesperrt)
    verlauf.vermerken(tmp_path / "Brief.pdf", None)
