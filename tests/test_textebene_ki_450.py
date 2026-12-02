"""Tests für #450: Mit KI entzifferten Text als unsichtbare Textebene in die PDF schreiben."""
from __future__ import annotations

import pymupdf

from src.core import handschrift_ki
from src.search import extract, textebene, textebene_ki
from tests import helfer_suche as h


def _konfig(tmp_path):
    ablage = tmp_path / "Ablage"
    ablage.mkdir(exist_ok=True)
    return h.konfig_fuer(tmp_path, wurzeln=[str(ablage)], textebene="alle"), ablage


def test_text_pdf_baut_unsichtbare_durchsuchbare_textebene():
    daten = textebene_ki.text_pdf(595.0, 842.0, "Liebe Grüße\nRechnung 42")
    assert daten is not None
    with pymupdf.open(stream=daten, filetype="pdf") as doc:
        assert doc.page_count == 1
        text = doc[0].get_text("text")
        assert "Liebe Grüße" in text
        assert "Rechnung 42" in text
        assert extract.hat_ocr_textebene(doc[0])


def test_textebene_schreiben_legt_ebene_auf_scan_und_ersetzt_eigene(tmp_path):
    konfig, ablage = _konfig(tmp_path)
    scan = h.scan_pdf(ablage / "notiz.pdf", [])

    erg1 = handschrift_ki.textebene_schreiben(scan, {1: "Handschrift erster Versuch"}, konfig=konfig)
    assert erg1["status"] == "geschrieben"
    assert erg1["sicherung"]
    with pymupdf.open(scan) as doc:
        assert "Handschrift erster Versuch" in doc[0].get_text("text")
        assert extract.hat_ocr_textebene(doc[0])

    # Zweiter Lauf mit KI-Text ersetzt die frühere eigene Textebene, ohne alten Text zu doppeln
    erg2 = handschrift_ki.textebene_schreiben(scan, {1: "Handschrift korrigiert"}, konfig=konfig)
    assert erg2["status"] == "geschrieben"
    assert erg2["ersetzt"] == [1]
    with pymupdf.open(scan) as doc:
        txt = doc[0].get_text("text")
        assert "Handschrift korrigiert" in txt
        assert "Handschrift erster Versuch" not in txt


def test_textebene_schreiben_laesst_fremden_text_unberuehrt(tmp_path):
    konfig, ablage = _konfig(tmp_path)
    pdf = h.pdf_mit_text(ablage / "echt.pdf", ["Originaler Briefinhalt mit mehr als 25 Zeichen."])

    erg = handschrift_ki.textebene_schreiben(pdf, {1: "KI-Text"}, konfig=konfig)
    assert erg["status"] == "vorhanden"
    assert erg["belassen"] == [1]
    with pymupdf.open(pdf) as doc:
        assert "Originaler Briefinhalt" in doc[0].get_text("text")
        assert "KI-Text" not in doc[0].get_text("text")


def test_zeilen_filtert_steuerzeichen_und_bricht_lange_zeilen():
    ergebnis = textebene_ki.zeilen("Hallo\tWelt\n\n" + "a" * 200)
    assert ergebnis[0] == "Hallo Welt"
    assert len(ergebnis) >= 3
    assert textebene.ebene_hat_text(textebene_ki.text_pdf(400, 600, "Test"))
