"""Feld "Absetzbar" im Detail-Panel (Issue #511): leer / ja / teilweise / nein, aus der PDF
gelesen, beim Ablegen gespeichert und in der Steuerauswertung gezaehlt.

Fixtures wie in tests/test_einheiten_257_gui.py; Betraege und Namen sind erfunden.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from src.core.pdf_metadata import PDFMetadata, read_metadata, write_metadata
from tests import helfer_suche as h
from tests.test_auto_next_after_move_gui import (  # noqa: F401 - Fixtures
    _make_scan_folder,
    _prime_cache,
    fresh_singletons,
    main_window,
)
from tests.test_schlagwoerter_231_gui import panel_ohne_threads  # noqa: F401 - Fixture


def _ki(name: str, **metadata):
    return SimpleNamespace(name=name, filename=name, reason="KI", confidence=0.9, source="llm", metadata=metadata)


def test_feld_absetzbar_auswahl_und_wert_aus_der_pdf(qtbot, tmp_path, panel_ohne_threads):
    DetailPanel = panel_ohne_threads
    pdf = h.pdf_mit_text(tmp_path / "beleg.pdf", ["Rechnung"])
    panel = DetailPanel()
    qtbot.addWidget(panel)
    panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Rechnung", keywords=[])

    feld = panel._metadata_inputs["steuerlich_absetzbar"]
    assert feld.text() == "" and "steuerlich_absetzbar" not in panel.get_metadata()
    feld.setCurrentIndex(feld.findData("teilweise"))          # wie eine Auswahl mit der Maus
    assert panel.get_metadata()["steuerlich_absetzbar"] == "teilweise"
    assert panel._metadata_source == "user"

    # Wert aus der Datei erscheint beim Oeffnen und gilt als gespeichert
    assert write_metadata(pdf, PDFMetadata(steuerlich_absetzbar="ja"))
    panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Rechnung", keywords=[])
    panel._on_pdf_metadata_read(pdf, read_metadata(pdf))
    assert feld.text() == "ja" and panel._metadata_source == "pdf"

    # Fremder Wert (anderes Programm) bleibt sichtbar und geht nicht verloren
    feld.setText("Ja ")
    assert feld.text() == "ja"
    feld.setText("50 %")
    assert feld.text() == "50 %" and feld.currentText() == "50 %"
    feld.setText("nein")
    assert feld.count() == 4 and feld.text() == "nein"
    feld.clear()
    assert feld.text() == ""


def _select(main_window, scan: Path, name: str) -> Path:
    main_window._navigate_to_folder(scan)
    _prime_cache(main_window, [w.pdf_path for w in main_window.pdf_widgets])
    pdf = scan / name
    main_window.on_pdf_clicked(pdf)
    main_window.detail_panel.name_input.setText(name)
    return pdf


def test_ablegen_mit_absetzbar_zaehlt_in_der_steuerauswertung(main_window, fresh_singletons, monkeypatch):
    tmp = fresh_singletons["tmp_path"]
    scan = _make_scan_folder(tmp, ["a.pdf", "b.pdf"])
    ziel = tmp / "Ablage" / "Belege"
    ziel.mkdir(parents=True)
    main_window.config.add_target_folder(ziel.parent)
    main_window.folder_manager.add_folder(ziel.parent)
    main_window.load_folders()
    monkeypatch.setattr(main_window.pdf_cache, "get_llm_suggestions", lambda p: [
        _ki(Path(p).name, subject="Handwerker", korrespondent="Malerbetrieb Mustermann",
            betrag_brutto="119.00", steuerjahr="2026")])

    for name, wert in (("a.pdf", "ja"), ("b.pdf", "teilweise")):
        _select(main_window, scan, name)
        main_window.selected_pdf_text = "Rechnung Max Mustermann Malerarbeiten"  # ohne Text lernt nichts
        assert main_window.detail_panel.get_metadata()["steuerjahr"] == "2026"
        feld = main_window.detail_panel._metadata_inputs["steuerlich_absetzbar"]
        assert feld.text() == ""  # keine Vorbelegung vom selben Absender (bewusst nicht in #511)
        feld.setCurrentIndex(feld.findData(wert))
        main_window.on_suggestion_clicked(ziel)
        assert (ziel / name).exists()

    zeilen = [z for z in main_window.db.get_steuerauswertung() if z["steuerjahr"] == "2026"]
    assert len(zeilen) == 1
    assert zeilen[0]["summe_absetzbar"] == 119.0 and zeilen[0]["summe_teilweise"] == 119.0
