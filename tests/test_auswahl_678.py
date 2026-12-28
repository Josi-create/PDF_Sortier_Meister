"""Fertige Vorschläge ohne erneuten Klick (#678)."""
import pytest
from PyQt6.QtTest import QTest

from tests.test_detail_panel_llm_refresh_gui import _prepare, _llm_arrives
from tests.test_main_window_gui import fresh_singletons, main_window  # noqa: F401


def test_einzelauswahl_nach_strg_klick(main_window, tmp_path):
    win = main_window
    pdf = _prepare(win, tmp_path)
    zweite = tmp_path / "zweite.pdf"
    win.selected_pdfs = [pdf, zweite]
    win.on_pdf_ctrl_clicked(zweite)
    _llm_arrives(win, pdf)
    assert win.detail_panel.get_metadata()["korrespondent"] == "Testfirma GmbH"


def test_hintergrundanalyse_aktualisiert_nur_aktive_datei(main_window, tmp_path, monkeypatch):
    win = main_window
    pdf = _prepare(win, tmp_path)
    result = win.pdf_cache.get(pdf)
    aufrufe = []
    monkeypatch.setattr(win, "_apply_analysis_result", lambda p, r: aufrufe.append((p, r)))
    win._on_pdf_analyzed(pdf)
    assert aufrufe == [(pdf, result)]
    win.selected_pdf = tmp_path / "andere.pdf"
    win._on_pdf_analyzed(pdf)
    assert len(aufrufe) == 1


def test_keine_doppelte_anzeige_oder_verlorene_eingabe(main_window, tmp_path, monkeypatch):
    win = main_window
    pdf = _prepare(win, tmp_path)
    result = win.pdf_cache.get(pdf)
    monkeypatch.setattr(win.classifier, "is_model_ready", lambda: True)
    win._on_analysis_result_ready(pdf, result)
    monkeypatch.setattr(win, "_apply_analysis_result", lambda *_: aufrufe.append(True))
    aufrufe = []
    win._on_pdf_analyzed(pdf)
    QTest.keyClicks(win.detail_panel.name_input, "Mein Name")
    assert win.detail_panel.has_user_edits()
    from dataclasses import replace
    win.pdf_cache._cache[pdf] = replace(result, extracted_text="Neue Analyse")
    win._on_pdf_analyzed(pdf)
    assert not aufrufe

def test_indexlauf_und_analyse_sind_getrennt(main_window, tmp_path, monkeypatch):
    from src.search.indexer import Indexer
    from tests import helfer_suche as h
    from src.core.pdf_cache import PDFAnalysisResult

    ordner = tmp_path / "Demo"
    ordner.mkdir()
    pdf = h.pdf_mit_text(ordner / "Beleg.pdf", ["Rechnung Testfirma"])
    config = h.konfig_fuer(tmp_path, wurzeln=[str(ordner)])
    win = main_window
    win.selected_pdf = pdf
    win.selected_pdfs = []
    win.detail_panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="", keywords=[])
    monkeypatch.setattr(win.classifier, "is_model_ready", lambda: True)
    monkeypatch.setattr(win.pdf_cache, "request_analysis", lambda *a, **k: pytest.fail("neue Analyse"))
    assert Indexer(config, synchron=True).lauf() == 0
    assert win.detail_panel.name_input.text() == ""
    result = PDFAnalysisResult(pdf_path=pdf, extracted_text="Rechnung Testfirma",
                               keywords=["rechnung"], dates=[], file_modified=pdf.stat().st_mtime)
    win.pdf_cache._cache[pdf] = result
    win._on_pdf_analyzed(pdf)
    assert win.selected_pdf_text == "Rechnung Testfirma"
    _llm_arrives(win, pdf)
    assert win.detail_panel.get_metadata()["korrespondent"] == "Testfirma GmbH"
