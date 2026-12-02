"""Schlagwoerter an der Oberflaeche, Issue #314: Beim Speichern gilt die schon vorhandene Schreibweise.

Alle Dokumente und Schlagwoerter sind erfunden.
"""
from __future__ import annotations

import pytest

from src.core import schlagwoerter as sw
from src.core.pdf_metadata import PDFMetadata, read_metadata, write_metadata
from src.search.meldungen import meldungen
from tests import helfer_suche as h
from tests.test_schlagwoerter_231_gui import hauptfenster, index_konfig  # noqa: F401 - Fixtures


@pytest.fixture
def panel(qtbot, monkeypatch):
    """DetailPanel ohne Hintergrund-Threads, mit drei schon benutzten Schlagwoertern."""
    from src.gui.detail_panel import DetailPanel

    monkeypatch.setattr(DetailPanel, "_vorschau_laden", lambda self, pfad: None)
    monkeypatch.setattr(DetailPanel, "_start_metadata_reader", lambda self, pfad: None)
    sw.quelle_setzen(lambda haeufigste=None: ["Haus", "Steuer", "Steuer/Werbungskosten"])
    p = DetailPanel()
    qtbot.addWidget(p)
    yield p
    sw.quelle_setzen(None)


def test_neu_getipptes_bekommt_die_vorhandene_schreibweise(panel, tmp_path):
    pdf = h.pdf_mit_text(tmp_path / "Bürostuhl.pdf", ["Rechnung Buerostuhl"])
    panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Rechnung Buerostuhl", keywords=["rechnung"])
    feld = panel._metadata_inputs["schlagwoerter"]

    feld.setText("steuer/werbungskosten, haus, Garten")
    assert panel.get_metadata()["schlagwoerter"] == "Steuer/Werbungskosten, Haus, Garten"

    # nach dem Speichern zeigt das Feld, was gespeichert wurde, und gilt als gespeichert
    panel.mark_metadata_saved()
    assert feld.text() == "Steuer/Werbungskosten, Haus, Garten"
    assert panel._metadata_source == "pdf"
    assert panel.get_metadata() == panel._saved_metadata_snapshot
    assert feld.choices() == ["Garten", "Haus", "Steuer", "Steuer/Werbungskosten"]


def test_schlagwoerter_der_datei_bleiben_wie_sie_sind(panel, tmp_path):
    pdf = h.pdf_mit_text(tmp_path / "alt.pdf", ["Rechnung"])
    assert write_metadata(pdf, PDFMetadata(keywords="rechnung", schlagwoerter="steuer/werbungskosten"))
    panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Rechnung", keywords=["rechnung"])
    panel._on_pdf_metadata_read(pdf, read_metadata(pdf))
    feld = panel._metadata_inputs["schlagwoerter"]

    # nur ansehen aendert nichts: die Schreibweise der Datei bleibt, nichts gilt als geaendert
    assert feld.text() == "steuer/werbungskosten"
    assert panel.get_metadata()["schlagwoerter"] == "steuer/werbungskosten"
    assert panel._saved_metadata_snapshot["schlagwoerter"] == "steuer/werbungskosten"

    # ein dazu getipptes Schlagwort wird angeglichen, das vorhandene bleibt
    feld.setText("steuer/werbungskosten, HAUS")
    assert panel.get_metadata()["schlagwoerter"] == "steuer/werbungskosten, Haus"


def test_metadaten_speichern_schreibt_die_vorhandene_schreibweise_in_die_pdf(
        qtbot, hauptfenster, tmp_path, monkeypatch):  # noqa: F811
    win = hauptfenster
    monkeypatch.setattr(type(win.detail_panel), "_start_metadata_reader", lambda self, pfad: None)
    monkeypatch.setattr(type(win.detail_panel), "_vorschau_laden", lambda self, pfad: None)
    # das Hauptfenster laedt die schon benutzten Schlagwoerter nach dem Start im Hintergrund
    qtbot.waitUntil(lambda: win.detail_panel._schlagwort_wahl == ["Steuer", "Steuer/Werbungskosten"], timeout=10000)

    pdf = tmp_path / "Ablage" / "ohne.pdf"
    win.detail_panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Dokument", keywords=["rechnung"])
    win.selected_pdf_keywords = ["rechnung"]
    feld = win.detail_panel._metadata_inputs["schlagwoerter"]
    feld.setText("steuer/werbungskosten, büro")
    win._on_save_metadata_in_place()

    assert read_metadata(pdf).schlagwoerter == "Steuer/Werbungskosten, büro"
    assert feld.text() == "Steuer/Werbungskosten, büro"
    assert meldungen.warten(10.0)
    # im Programm gespeichert: "büro" steht sofort in den Listen, obwohl nur ein Dokument es traegt
    assert win.db.suchindex.schlagwoerter() == ["büro", "Steuer", "Steuer/Werbungskosten"]
