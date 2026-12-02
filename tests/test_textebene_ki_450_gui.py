"""GUI-Tests für #450: Checkbox im Handschrift-Ergebnisdialog und Übernahme in PDF + Undo."""
from __future__ import annotations

from types import SimpleNamespace

import pymupdf
from PyQt6.QtWidgets import QMessageBox

from src.core import handschrift_ki
from src.gui.ocr_schwer_lesbar import HandschriftErgebnisDialog, OcrSchwerLesbar
from src.search import extract
from tests import helfer_suche as h
from tests.test_stack_pdfs_gui import fresh_singletons, main_window, no_background_threads  # noqa: F401 - Fixtures


def test_dialog_hat_textebene_kaestchen_und_merkt_wahl(qtbot):
    dlg = HandschriftErgebnisDialog({1: "Hallo"}, textebene=True)
    qtbot.addWidget(dlg)
    assert dlg.textebene_check.isChecked() is True

    dlg2 = HandschriftErgebnisDialog({1: "Hallo"}, textebene=False)
    qtbot.addWidget(dlg2)
    assert dlg2.textebene_check.isChecked() is False


def test_uebernehmen_schreibt_textebene_und_stellt_undo_bereit(
    main_window, fresh_singletons, tmp_path, monkeypatch
):
    scan_dir = tmp_path / "scan"
    scan_dir.mkdir()
    scan = h.scan_pdf(scan_dir / "zettel.pdf", [])
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(scan_dir)], textebene="alle")

    monkeypatch.setattr(handschrift_ki, "vorhandener_text", lambda *_a, **_kw: False)
    monkeypatch.setattr(handschrift_ki, "text_uebernehmen", lambda *_a, **_kw: {"index": True, "seiten": 1, "fehler": None})
    echt = handschrift_ki.textebene_schreiben
    monkeypatch.setattr(
        handschrift_ki,
        "textebene_schreiben",
        lambda p, t, konfig=konfig: echt(p, t, konfig=konfig),
    )
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **kw: QMessageBox.StandardButton.Ok))

    helfer = OcrSchwerLesbar(main_window)
    monkeypatch.setattr(helfer, "_ki_metadaten_nach_analyse", lambda *_a: None)
    helfer._uebernehmen(scan, {1: "Entzifferte Handschrift"}, als_textebene=True)

    with pymupdf.open(scan) as doc:
        assert "Entzifferte Handschrift" in doc[0].get_text("text")
        assert extract.hat_ocr_textebene(doc[0])

    # Strg+Z stellt das Original ohne Textebene wieder her
    assert main_window._undo_stack
    assert main_window._undo_stack[-1]["type"] == "seiten"
    main_window.undo_last_action()
    with pymupdf.open(scan) as doc:
        assert "Entzifferte Handschrift" not in doc[0].get_text("text")
