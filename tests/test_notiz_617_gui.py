"""GUI-Tests zu Issue #617: Notiz und uebrige Angaben einer reinen XRechnung (.xml) stehen im
Suchindex, die Datei bleibt unveraendert; bei Word, Excel und Bildern geht eine Notiz nicht mehr
still verloren.

Fixtures und Hilfen aus tests/test_office_gui.py (tmp-Pfade, nie die echte Config). Alle Angaben erfunden.
"""
from __future__ import annotations

from src.core import erechnung
from src.core.pdf_metadata import PDFMetadata, nur_im_suchindex, write_metadata
from src.search.meldungen import meldungen
from tests.helfer_xrechnung import ubl_xml
from tests.test_office_gui import (  # noqa: F401 - Fixtures
    _ja,
    _prime_text,
    fresh_singletons,
    main_window,
)

NOTIZ = "Bezahlt am 03.12., Garantie bis 2028"


def _scan(tmp_path):
    scan = tmp_path / "Scan"
    scan.mkdir()
    (scan / "Rechnung Werkstatt.xml").write_bytes(ubl_xml())
    (scan / "einstellungen.xml").write_text("<config><wert>1</wert></config>", encoding="utf-8")  # keine Rechnung
    (scan / "Brief.docx").write_bytes(b"PK")
    return scan


def _index(main_window, pfad) -> dict:
    assert meldungen.warten(10.0)
    return main_window.db.suchindex.dokument_nach_pfad(str(pfad)) or {}


def test_write_metadata_nimmt_xrechnung_an_und_laesst_sie_unveraendert(tmp_path):
    scan = _scan(tmp_path)
    xml = scan / "Rechnung Werkstatt.xml"
    vorher = xml.read_bytes()
    assert nur_im_suchindex(xml)
    assert not nur_im_suchindex(scan / "einstellungen.xml") and not nur_im_suchindex(scan / "Brief.docx")
    daten = PDFMetadata(notiz=NOTIZ, schlagwoerter="Auto")
    assert write_metadata(xml, daten) is True
    assert daten.keywords == "Auto"  # Gesamtwert fuer den Suchindex
    assert xml.read_bytes() == vorher
    assert write_metadata(scan / "einstellungen.xml", PDFMetadata(notiz=NOTIZ)) is False
    assert write_metadata(scan / "Brief.docx", PDFMetadata(notiz=NOTIZ)) is False


def test_notiz_an_xrechnung_steht_im_suchindex_und_ist_nach_dem_wechsel_noch_da(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    xml = scan / "Rechnung Werkstatt.xml"
    vorher = xml.read_bytes()

    main_window._on_notiz_speichern(xml, NOTIZ)

    assert "Notiz gespeichert" in main_window.statusbar.currentMessage()
    assert _index(main_window, xml).get("notiz") == NOTIZ
    assert xml.read_bytes() == vorher
    meta, daten = erechnung.metadaten_lesen(
        xml, index_eintrag=lambda p: main_window.db.suchindex.dokument_nach_pfad(str(p)))
    assert daten is not None and meta.notiz == NOTIZ  # so liest sie das Detail-Panel wieder

    main_window._on_notiz_speichern(xml, "")
    assert not _index(main_window, xml).get("notiz")


def test_notiz_an_word_datei_wird_gemeldet_statt_still_verloren(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    main_window.statusbar.clearMessage()

    main_window._on_notiz_speichern(scan / "Brief.docx", NOTIZ)
    assert "Notiz nicht gespeichert" in main_window.statusbar.currentMessage()

    main_window.statusbar.clearMessage()
    main_window._on_notiz_speichern(scan / "Brief.docx", "  ")  # nichts eingetippt: keine Meldung
    assert main_window.statusbar.currentMessage() == ""


def test_metadaten_speichern_bei_xrechnung_geht_in_den_suchindex(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    xml = scan / "Rechnung Werkstatt.xml"
    vorher = xml.read_bytes()
    _prime_text(main_window, xml)
    main_window.on_pdf_clicked(xml)
    panel = main_window.detail_panel
    panel._metadata_inputs["steuerjahr"].setText("2026")
    panel._metadata_inputs["notiz"].setPlainText(NOTIZ)

    main_window._on_save_metadata_in_place()

    assert "gespeichert" in main_window.statusbar.currentMessage()
    assert "nur in PDFs" not in main_window.statusbar.currentMessage()
    eintrag = _index(main_window, xml)
    assert (eintrag.get("steuerjahr"), eintrag.get("notiz")) == ("2026", NOTIZ)
    assert xml.read_bytes() == vorher


def test_umbenennen_und_speichern_behaelt_die_endung_xml(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    xml = scan / "Rechnung Werkstatt.xml"
    vorher = xml.read_bytes()
    _prime_text(main_window, xml)
    main_window.on_pdf_clicked(xml)
    panel = main_window.detail_panel
    panel._metadata_inputs["notiz"].setPlainText(NOTIZ)
    panel.name_input.setText("2026-11-30_Rechnung_Werkstatt")

    main_window._on_rename_and_save_metadata()

    neu = scan / "2026-11-30_Rechnung_Werkstatt.xml"
    assert neu.exists() and not xml.exists() and not list(scan.glob("*.pdf"))
    assert neu.read_bytes() == vorher
    assert _index(main_window, neu).get("notiz") == NOTIZ


def test_ablegen_nimmt_notiz_der_xrechnung_mit(main_window, fresh_singletons, monkeypatch):  # noqa: F811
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
    panel = main_window.detail_panel
    panel._metadata_inputs["notiz"].setPlainText(NOTIZ)
    panel.name_input.setText("2026-11-30_Rechnung_Werkstatt")

    main_window.on_suggestion_clicked(ziel)

    neu = ziel / "2026-11-30_Rechnung_Werkstatt.xml"
    assert neu.exists() and neu.read_bytes() == vorher
    main_window._wait_for_metadata_writes([neu])
    assert _index(main_window, neu).get("notiz") == NOTIZ


def test_f2_meldung_nennt_xml_und_die_mitte(main_window, fresh_singletons):  # noqa: F811
    scan = _scan(fresh_singletons["tmp_path"])
    main_window._navigate_to_folder(scan)
    main_window.on_pdf_rename(scan / "Rechnung Werkstatt.xml")
    text = main_window.statusbar.currentMessage()
    assert "XML" in text and "Mitte" in text
