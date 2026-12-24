"""Ordnerweise Dateinamen bearbeiten (#600)."""

import fitz
import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFileDialog, QMessageBox

from src.gui.verzeichnis_umbenennen import VerzeichnisDialog, verzeichnis_umbenennen
from tests.test_auto_next_after_move_gui import fresh_singletons, main_window  # noqa: F401


@pytest.fixture
def ordner(tmp_path):
    pfad = tmp_path / "Briefe für März"
    pfad.mkdir()
    for name in ("a.pdf", "b.PDF", "c.pdf"):
        with fitz.open() as pdf:
            pdf.new_page().insert_text((50, 50), f"Ein Brief an das Musterwerk. Datei {name}.")
            pdf.save(pfad / name)
    return pfad


def _dialog(qtbot, win, ordner):
    dialog = VerzeichnisDialog(win, sorted(ordner.iterdir()))
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitUntil(dialog.ok.isEnabled, timeout=15000)
    return dialog


def test_vorlage_korrigieren_und_alle_zurueck(qtbot, main_window, ordner):
    win = main_window
    win.config.set("filename_pattern", "{kontakt}_{kategorie}")
    win.detail_panel.vorab_listen_setzen({"korrespondenten": ["Musterwerk"]})
    feld = win.detail_panel._metadata_inputs["korrespondent"]
    assert feld.completer().model().stringList() == ["Musterwerk"]
    vorher = {p: p.read_bytes() for p in ordner.iterdir()}
    d = _dialog(qtbot, win, ordner)
    t = d.tabelle
    assert len(d.stand) == 3
    assert t.cellWidget(0, 1).value() == 100
    assert t.cellWidget(0, 3).itemText(0) == "Musterwerk"
    t.cellWidget(0, 2).setEditText("Rechnung")
    t.cellWidget(0, 3).setEditText("Beispiel")
    assert t.cellWidget(0, 4).text() == "Beispiel_Rechnung.pdf"
    t.cellWidget(1, 4).setText("Eigener Name")
    t.item(2, 0).setCheckState(Qt.CheckState.Unchecked)
    d.ok.click()
    assert {p.name for p in ordner.iterdir()} == {"Beispiel_Rechnung.pdf", "Eigener Name.pdf", "c.pdf"}
    assert len(win._undo_stack[-1]["moves"]) == 2
    win.undo_last_action()
    assert {p: p.read_bytes() for p in ordner.iterdir()} == vorher


def test_kollision_abbruch_und_fremde_aenderung(qtbot, main_window, ordner, monkeypatch):
    vorher = set(ordner.iterdir())
    d = _dialog(qtbot, main_window, ordner)
    for i in range(2):
        d.tabelle.cellWidget(i, 4).setText("c")
    d.tabelle.item(2, 0).setCheckState(Qt.CheckState.Unchecked)
    with monkeypatch.context() as m:
        m.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No)
        d.ok.click()
    assert set(ordner.iterdir()) == vorher
    assert d.tabelle.cellWidget(0, 4).text() == "c (1).pdf"
    assert d.tabelle.cellWidget(1, 4).text() == "c (2).pdf"
    (ordner / "a.pdf").write_bytes(b"ersetzt")
    d.ok.click()
    assert (ordner / "a.pdf").read_bytes() == b"ersetzt"
    assert (ordner / "c (2).pdf").exists()
    assert len(main_window._undo_stack[-1]["moves"]) == 1


def test_verzeichnis_keine_unterordner_oder_fremdformate(main_window, ordner, monkeypatch):
    (ordner / "Anhang.txt").touch()
    (ordner / "Archiv").mkdir()
    (ordner / "Archiv" / "d.pdf").touch()
    vorher = main_window.file_manager.scan_folder
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: str(ordner))

    def abbrechen(dialog):
        assert [p.name for p in dialog.dateien] == ["a.pdf", "b.PDF", "c.pdf"]
        dialog.reject()

    monkeypatch.setattr(VerzeichnisDialog, "exec", abbrechen)
    verzeichnis_umbenennen(main_window)
    assert main_window.file_manager.scan_folder == vorher
    assert not main_window._undo_stack


def test_defekte_pdf_auslassen_leeren_namen_korrigieren(qtbot, main_window, ordner, monkeypatch):
    (ordner / "a.pdf").write_bytes(b"defekt")
    d = _dialog(qtbot, main_window, ordner)
    assert len(d.stand) == 2
    assert d.tabelle.item(0, 0).checkState() == Qt.CheckState.Unchecked
    d.tabelle.cellWidget(1, 4).clear()
    meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: meldungen.append(args[2]))
    d.ok.click()
    assert meldungen
    assert d.isVisible()
    assert not main_window._undo_stack
    d.reject()
    assert d.stopp.is_set() and not d.timer.isActive()


def test_freier_text_ohne_gespeicherten_betreff(qtbot, main_window, ordner):
    main_window.config.set("filename_pattern", "Brief_{text}")
    d = _dialog(qtbot, main_window, ordner)
    d.tabelle.cellWidget(0, 2).setEditText("Vertrag")
    d.tabelle.cellWidget(0, 3).setEditText("Werk")
    assert d.tabelle.cellWidget(0, 4).text() == "Brief_Vertrag-Werk.pdf"
    d.reject()
