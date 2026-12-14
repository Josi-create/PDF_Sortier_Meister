"""Issue #601: E-Rechnungen (ZUGFeRD, Factur-X) erkennen und beim Ablegen nicht veraendern.

Befund zu Schritt 1 (Musterdatei ``helfer_erechnung.zugferd_pdf``): Das bisherige Schreiben der
Metadaten liess die XML-Anlage, ``/AF`` und die PDF/A-Kennung heil, veraenderte die Datei aber
(Info-Dict mit eigenen Schluesseln, neue Pruefsumme). Seit #601 bleibt sie Byte fuer Byte gleich.
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

import pikepdf
import pytest

from src.core import erechnung
from src.core.pdf_metadata import PDFMetadata, write_metadata
from tests.helfer_erechnung import cii_xml, zugferd_pdf


def _summe(pfad: Path) -> str:
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


def _einfache_pdf(pfad: Path) -> Path:
    import pymupdf

    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Brief an Max Mustermann")
    doc.new_page().insert_text((72, 72), "Seite 2")
    doc.save(str(pfad))
    doc.close()
    return pfad


@pytest.fixture
def rechnung(tmp_path) -> Path:
    return zugferd_pdf(tmp_path / "Rechnung Muster GmbH.pdf")


def test_erkennt_eingebettete_rechnung(rechnung, tmp_path):
    assert erechnung.anlage_name(rechnung) == "factur-x.xml"
    assert erechnung.ist_erechnung(rechnung)
    assert erechnung.rechnung_xml(rechnung) == cii_xml()
    assert not erechnung.ist_erechnung(_einfache_pdf(tmp_path / "brief.pdf"))
    assert not erechnung.ist_erechnung(tmp_path / "fehlt.pdf")
    (tmp_path / "notiz.txt").write_text("factur-x.xml", encoding="utf-8")
    assert not erechnung.ist_erechnung(tmp_path / "notiz.txt")


@pytest.mark.parametrize("name", ["zugferd-invoice.xml", "ZUGFeRD-invoice.xml", "xrechnung.xml"])
def test_erkennt_alle_ueblichen_namen(tmp_path, name):
    assert erechnung.anlage_name(zugferd_pdf(tmp_path / "r.pdf", name=name)) == name


def test_andere_anlage_ist_keine_erechnung(tmp_path):
    pfad = zugferd_pdf(tmp_path / "r.pdf", name="lieferschein.xml")
    assert not erechnung.ist_erechnung(pfad)


def test_umlaute_im_pfad(tmp_path):
    ordner = tmp_path / "Rechnungen Müller & Söhne"
    ordner.mkdir()
    assert erechnung.ist_erechnung(zugferd_pdf(ordner / "Größe.pdf"))


def test_bisheriges_schreiben_liess_anlage_und_pdfa_kennung_heil(rechnung):
    """Schritt 1 des Issues: so sah ``write_metadata`` vor #601 aus (direkt mit pikepdf nachgestellt)."""
    with pikepdf.open(rechnung, allow_overwriting_input=True) as pdf:
        with pdf.open_metadata() as meta:
            meta["dc:title"] = "Rechnung"
        pdf.docinfo["/Korrespondent"] = "Muster GmbH"
        pdf.save()
    with pikepdf.open(rechnung) as pdf:
        assert pdf.attachments["factur-x.xml"].get_file().read_bytes() == cii_xml()
        assert "/AF" in pdf.Root
        with pdf.open_metadata() as meta:
            assert meta.pdfa_status == "3B"
            assert meta.get("{urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#}DocumentType") == "INVOICE"


def test_write_metadata_laesst_erechnung_unveraendert(rechnung):
    vorher = _summe(rechnung)
    ok = write_metadata(rechnung, PDFMetadata(title="Rechnung", subject="Rechnungen", korrespondent="Muster GmbH",
                                              steuerjahr="2026", notiz="bezahlt", standort="Ordner 7"))
    assert ok is True
    assert _summe(rechnung) == vorher


@pytest.mark.parametrize("feld", ["steuerjahr", "kategorie", "schlagwort", "standort"])
def test_feld_fuer_alle_laesst_erechnung_unveraendert(rechnung, feld):
    """#602 trifft #601: Setzen und Strg+Z (auch das Entfernen eines vorher leeren Felds) fassen die Datei nicht an."""
    from src.core import feld_fuer_alle as kern

    vorher = _summe(rechnung)
    assert kern.setzen(rechnung, feld, "2026").status == "gesetzt"
    assert _summe(rechnung) == vorher
    assert kern.zuruecksetzen(rechnung, feld, None).status == "gesetzt"
    assert _summe(rechnung) == vorher


def test_write_metadata_schreibt_weiter_in_normale_pdf(tmp_path):
    pfad = _einfache_pdf(tmp_path / "brief.pdf")
    vorher = _summe(pfad)
    assert write_metadata(pfad, PDFMetadata(korrespondent="Max Mustermann"))
    assert _summe(pfad) != vorher


def test_drehen_und_seiten_bearbeiten_gesperrt(rechnung):
    from src.core import pdf_rotate, pdf_seiten

    vorher = _summe(rechnung)
    with pytest.raises(pdf_rotate.DrehenNichtMoeglich, match="E-Rechnung"):
        pdf_rotate.rotate_pdf(rechnung, 90)
    with pytest.raises(pdf_rotate.DrehenNichtMoeglich, match="E-Rechnung"):
        pdf_seiten.seitenzahl(rechnung)
    with pytest.raises(pdf_rotate.DrehenNichtMoeglich, match="E-Rechnung"):
        pdf_seiten.duplex_schreiben(rechnung, rechnung, rechnung.with_name("neu.pdf"))
    assert _summe(rechnung) == vorher


def test_ausrichten_gesperrt(rechnung):
    import pymupdf

    from src.core import pdf_rotate

    with pymupdf.open(str(rechnung)) as doc, pytest.raises(pdf_rotate.DrehenNichtMoeglich, match="E-Rechnung"):
        pdf_rotate._schreibbar(doc)


def test_textebene_laesst_erechnung_aus(rechnung):
    import pymupdf

    from src.search import textebene

    with pymupdf.open(str(rechnung)) as doc:
        assert textebene.dokument_grund(doc) == "erechnung"
    assert "erechnung" in textebene.DAUERHAFT
    assert "erechnung" in textebene.GRUENDE


def test_pruefen_veraenderbar(rechnung, tmp_path):
    erechnung.pruefen_veraenderbar([_einfache_pdf(tmp_path / "brief.pdf")])
    with pytest.raises(erechnung.ErechnungGeschuetzt):
        erechnung.pruefen_veraenderbar([tmp_path / "brief.pdf", rechnung])


def test_vorpruefung_meldet_erechnung_und_bricht_ab(qtbot, monkeypatch, rechnung, tmp_path):
    from PyQt6.QtWidgets import QMessageBox, QWidget

    from src.gui import nicht_lesbar

    meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, titel, text: meldungen.append(text))
    fenster = QWidget()
    qtbot.addWidget(fenster)
    brief = _einfache_pdf(tmp_path / "brief.pdf")
    assert nicht_lesbar.melden_falls_nicht_lesbar(fenster, "PDF trennen", [brief]) is False
    assert nicht_lesbar.melden_falls_nicht_lesbar(fenster, "PDF trennen", [brief, rechnung]) is True
    assert len(meldungen) == 1
    assert rechnung.name in meldungen[0] and "E-Rechnung" in meldungen[0]


def test_kachel_zeigt_hinweis(qtbot, rechnung, tmp_path):
    from src.gui.pdf_thumbnail import PDFThumbnailWidget, ThumbnailLoaderThread

    namen = []
    lader = ThumbnailLoaderThread(rechnung)
    lader.erechnung_erkannt.connect(namen.append)
    lader.run()
    assert namen == ["factur-x.xml"]

    kachel = PDFThumbnailWidget(rechnung)
    qtbot.addWidget(kachel)
    assert kachel.erechnung_label.isHidden()
    kachel.erechnung = "factur-x.xml"
    assert not kachel.erechnung_label.isHidden()
    assert "E-Rechnung (factur-x.xml)" in kachel.toolTip()
    kachel.set_kopie_hinweis("kopiert nach Steuer")  # Streifen unten: der Hinweis rueckt darueber
    assert kachel.erechnung_label.geometry().bottom() < kachel.kopie_label.geometry().top()
    kachel.erechnung = ""
    assert kachel.erechnung_label.isHidden()
    assert "E-Rechnung" not in kachel.toolTip()


def test_kopie_behaelt_anlage(rechnung, tmp_path):
    """Umbenennen und Verschieben ist ein Datei-Vorgang: die Kopie ist Byte fuer Byte gleich."""
    ziel = tmp_path / "abgelegt" / "2026-12-01_Rechnung.pdf"
    ziel.parent.mkdir()
    shutil.move(str(rechnung), str(ziel))
    assert erechnung.rechnung_xml(ziel) == cii_xml()
