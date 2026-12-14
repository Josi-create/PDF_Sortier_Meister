"""GUI-Tests: reine XRechnung (.xml) im Scan-Ordner (Issue #606, zweiter Teil).

Fixtures und Hilfen aus tests/test_office_gui.py (tmp-Pfade, nie die echte Config). Alle Angaben erfunden.
"""
from __future__ import annotations

import pytest

from src.core import xrechnung_ansicht as xa
from tests.helfer_erechnung import cii_xml
from tests.helfer_xrechnung import ubl_xml
from tests.test_bild_gui import _fragen
from tests.test_office_gui import (  # noqa: F401 - Fixtures
    _ja,
    _prime_cache_on_load,
    _prime_text,
    fresh_singletons,
    main_window,
)

braucht_saxon = pytest.mark.skipif(not xa.saxon_verfuegbar(), reason="saxonche ist nicht installiert")


def _scan(tmp_path):
    scan = tmp_path / "Scan"
    scan.mkdir()
    (scan / "a.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    (scan / "Rechnung Werkstatt.xml").write_bytes(ubl_xml())
    (scan / "cii.XML").write_bytes(cii_xml())
    (scan / "einstellungen.xml").write_text("<config><wert>1</wert></config>", encoding="utf-8")  # keine Rechnung
    (scan / "Brief.docx").write_bytes(b"PK")
    return scan


def _kachel(mw, pfad):
    return next(w for w in mw.office_widgets if w.pdf_path == pfad)


def _menue(kachel) -> list[str]:
    return [a.text() for a in kachel._build_context_menu().actions() if not a.isSeparator()]


def test_xrechnung_erscheint_als_kachel(main_window, fresh_singletons):  # noqa: F811
    from src.gui.office_thumbnail import XRECHNUNG_FARBE, _typfarbe

    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    assert sorted(w.pdf_path.name for w in main_window.office_widgets) == [
        "Brief.docx", "Rechnung Werkstatt.xml", "cii.XML"]
    k = _kachel(main_window, scan / "Rechnung Werkstatt.xml")
    assert k.typ_label.text() == "XML" and k.typ_label.toolTip() == "E-Rechnung (XRechnung)"
    assert _typfarbe(k.pdf_path) == XRECHNUNG_FARBE
    assert k._BASE_TOOLTIP.startswith("E-Rechnung (XRechnung, XML-Datei).")


def test_menue_ansicht_speichern_ohne_pdfa(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    k = _kachel(main_window, scan / "Rechnung Werkstatt.xml")
    texte = _menue(k)
    assert "Ansicht als PDF speichern" in texte and "In PDF umwandeln" not in texte
    assert not any("PDF/A" in t for t in texte)
    main_window.selected_pdfs = [scan / "Rechnung Werkstatt.xml", scan / "cii.XML"]
    texte = _menue(k)
    assert "In PDF umwandeln (2 Dateien)" in texte and not any("PDF/A" in t for t in texte)


def test_kachelbild_zeigt_angaben_der_rechnung(qtbot, tmp_path):
    from src.gui.office_thumbnail import kachelbild

    p = tmp_path / "r.xml"
    p.write_bytes(ubl_xml())
    bild = kachelbild(p)
    assert bild is not None and not bild.isNull()


def test_detail_panel_fuellt_felder_aus_der_xml(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    xml = scan / "Rechnung Werkstatt.xml"
    panel = main_window.detail_panel
    panel._current_pdf = xml
    panel.load_metadata_from_pdf(xml)
    assert panel._metadata_inputs["korrespondent"].text() == "Muster Werkstatt GmbH"
    assert "UBL-2026-042" in panel.erechnung_label.text() and "XML-Datei" in panel.erechnung_label.text()
    assert not panel.erechnung_label.isHidden()


def test_verschieben_behaelt_xml_unveraendert_und_macht_suchbar(main_window, fresh_singletons, monkeypatch):  # noqa: F811
    tmp = fresh_singletons["tmp_path"]
    scan = _scan(tmp)
    ziel = tmp / "Ziel"
    ziel.mkdir()
    main_window._navigate_to_folder(scan)
    xml = scan / "Rechnung Werkstatt.xml"
    vorher = xml.read_bytes()
    _prime_text(main_window, xml)
    main_window.on_pdf_clicked(xml)
    _ja(monkeypatch)
    main_window.detail_panel.name_input.setText("2026-11-30_Rechnung_Werkstatt")
    main_window.on_suggestion_clicked(ziel)
    neu = ziel / "2026-11-30_Rechnung_Werkstatt.xml"
    assert neu.exists() and not xml.exists() and not list(ziel.glob("*.pdf"))
    assert neu.read_bytes() == vorher  # das Original, Byte fuer Byte
    idx = main_window.db.suchindex
    d = idx.dokument_nach_pfad(str(neu))
    assert d is not None and d["format"] == "xml" and d["textstatus"] == "text"
    assert idx.suche("Bremsbeläge")["gesamt"] == 1


@braucht_saxon
def test_ansicht_speichern_fragt_nie_nach_dem_original(qtbot, main_window, fresh_singletons, monkeypatch):  # noqa: F811
    """Die XML-Datei ist das Original: Nach dem Speichern der Ansicht bietet das Programm nicht an, sie wegzuraeumen."""
    import pymupdf

    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    fragen = _fragen(monkeypatch, (True, True))  # wuerde gefragt, ginge das Original in den Papierkorb
    _prime_cache_on_load(main_window, monkeypatch)
    xml = scan / "Rechnung Werkstatt.xml"
    vorher = xml.read_bytes()
    main_window.on_office_convert(xml, False)
    qtbot.waitUntil(lambda: main_window._office_worker is None, timeout=20000)

    pdf = scan / "Rechnung Werkstatt (Ansicht).pdf"
    assert pdf.exists() and xml.exists() and xml.read_bytes() == vorher
    assert fragen == []
    with pymupdf.open(str(pdf)) as doc:
        assert "UBL-2026-042" in doc[0].get_text()


def test_ohne_saxonche_zeigt_die_vorschau_den_hinweis(qtbot, main_window, fresh_singletons, monkeypatch):  # noqa: F811
    from src.core import office_vorschau
    from src.gui import office_convert_worker as worker_mod

    tmp = fresh_singletons["tmp_path"]
    monkeypatch.setattr(xa, "saxon_verfuegbar", lambda: False)
    monkeypatch.setattr(worker_mod, "vorschau_pdf", lambda pfad: office_vorschau.vorschau_pdf(pfad, cache_dir=tmp / "cache"))
    scan = _scan(tmp)
    main_window._navigate_to_folder(scan)
    xml = scan / "cii.XML"
    _prime_text(main_window, xml)
    gezeigt = []
    monkeypatch.setattr(main_window.detail_panel.preview, "show_message", lambda text: gezeigt.append(text))
    w = next(x for x in main_window.pdf_widgets if x.pdf_path == xml)
    w.clicked.emit(w.pdf_path)
    assert main_window.selected_pdf == xml
    qtbot.waitUntil(lambda: main_window._office_vorschau_worker is None, timeout=20000)
    assert any("Vorschau nicht möglich" in t and "saxonche" in t for t in gezeigt), gezeigt
    assert xml.exists()
