"""Speicherort des gezeigten Dokuments: oben in der Mitte stehen Name und Ordner.

Wie links in "Sortieren" soll man auch bei einer Suche sehen, wo die ausgewaehlte PDF liegt.
"""
from __future__ import annotations

from pathlib import Path

import fitz
import pytest


def _make_pdf(path: Path, pages: int = 1) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    try:
        for i in range(pages):
            doc.new_page().insert_text((72, 72), f"Seite {i + 1}")
        doc.save(str(path))
    finally:
        doc.close()
    return path


@pytest.fixture
def panel(qtbot, monkeypatch, tmp_path):
    from src.core.pdf_metadata import PDFMetadata
    from src.gui import detail_panel as dp
    from src.utils import config as cfg_mod
    from src.utils import database as db_mod
    from tests.conftest import patch_singletons

    fresh_config = cfg_mod.Config(config_path=tmp_path / "config.json")
    patch_singletons(monkeypatch, {
        "get_config": lambda: fresh_config,
        "get_database": lambda: db_mod.Database(db_path=str(tmp_path / "p.db")),
    })
    monkeypatch.setattr("src.core.pdf_metadata.read_metadata", lambda p: PDFMetadata())
    p = dp.DetailPanel()
    qtbot.addWidget(p)
    p.resize(500, 900)
    p.show()
    return p


def _auswaehlen(qtbot, panel, pdf: Path) -> None:
    with qtbot.waitSignal(panel.preview.document_loaded, timeout=5000):
        panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="x", keywords=["rechnung"])


def test_kopf_nennt_ordner_der_auswahl(qtbot, panel, tmp_path):
    auswahl = _make_pdf(tmp_path / "Eingang" / "Auswahl.pdf")
    gemeldet: list = []
    panel.vorschau_dokument_geaendert.connect(gemeldet.append)
    _auswaehlen(qtbot, panel, auswahl)
    text = panel.header_label.text()
    assert "Auswahl.pdf" in text
    assert str(auswahl.parent) in text
    assert gemeldet[-1] == auswahl


def test_leeren_meldet_kein_dokument_und_leert_den_kopf(qtbot, panel, tmp_path):
    auswahl = _make_pdf(tmp_path / "Eingang" / "Auswahl.pdf")
    _auswaehlen(qtbot, panel, auswahl)
    gemeldet: list = []
    panel.vorschau_dokument_geaendert.connect(gemeldet.append)
    panel.clear()
    assert gemeldet[-1] is None
    assert panel.header_label.text() == ""


def test_neue_auswahl_meldet_neue_auswahl(qtbot, panel, tmp_path):
    a = _make_pdf(tmp_path / "Eingang" / "A.pdf")
    b = _make_pdf(tmp_path / "Eingang Ä" / "B.pdf")
    _auswaehlen(qtbot, panel, a)
    gemeldet: list = []
    panel.vorschau_dokument_geaendert.connect(gemeldet.append)
    _auswaehlen(qtbot, panel, b)
    assert gemeldet[-1] == b
    assert str(b.parent) in panel.header_label.text()


def test_chat_leiste_zeigt_name_und_ordner(qtbot, tmp_path):
    from src.gui.chat_view import ChatView
    from src.utils.database import Database
    from tests.test_chat_view_gui import ChatConfig, _StubLLM

    db = Database(db_path=str(tmp_path / "chat.db"))
    view = ChatView(db=db, hybrid_classifier=_StubLLM(available=False), chat_config=ChatConfig(), kompakt=True)
    qtbot.addWidget(view)
    view.show()
    assert not view.angezeigt_leiste.isVisible()

    pfad = tmp_path / "Steuer 2026" / "Handwerker" / "Rechnung.pdf"
    view.set_angezeigt(pfad)
    assert view.angezeigt_leiste.isVisible()
    assert "Rechnung.pdf" in view.angezeigt_label.text()
    assert str(pfad.parent) in view.angezeigt_label.text()
    assert view.angezeigt_leiste.toolTip() == str(pfad)

    gesendet: list = []
    view.im_ordner_anzeigen_requested.connect(gesendet.append)
    view.angezeigt_ordner_btn.menu().actions()[0].trigger()
    assert gesendet == [Path(pfad)]

    view.set_angezeigt(None)
    assert not view.angezeigt_leiste.isVisible()
