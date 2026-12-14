"""Issue #606 (erster Teil): Daten einer ZUGFeRD/Factur-X-Rechnung in Felder und Suche, Cent-Abgleich.

Alle Angaben sind erfunden.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.core import erechnung
from tests.helfer_erechnung import cii_xml, zugferd_pdf

UBL = b"""<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
  xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
  xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:ID>UBL-4711</cbc:ID>
  <cbc:IssueDate>2026-11-30</cbc:IssueDate>
  <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>
  <cac:AccountingSupplierParty><cac:Party>
    <cac:PartyName><cbc:Name>Muster Werkstatt</cbc:Name></cac:PartyName>
    <cac:PartyLegalEntity><cbc:RegistrationName>Muster Werkstatt GmbH</cbc:RegistrationName></cac:PartyLegalEntity>
  </cac:Party></cac:AccountingSupplierParty>
  <cac:AccountingCustomerParty><cac:Party>
    <cac:PartyLegalEntity><cbc:RegistrationName>Max Mustermann</cbc:RegistrationName></cac:PartyLegalEntity>
  </cac:Party></cac:AccountingCustomerParty>
  <cac:PaymentMeans><cbc:PaymentMeansCode>58</cbc:PaymentMeansCode>
    <cac:PayeeFinancialAccount><cbc:ID>DE02 1203 0000 0000 2020 51</cbc:ID></cac:PayeeFinancialAccount>
  </cac:PaymentMeans>
  <cac:TaxTotal>
    <cbc:TaxAmount currencyID="EUR">7.00</cbc:TaxAmount>
    <cac:TaxSubtotal>
      <cbc:TaxableAmount currencyID="EUR">100.00</cbc:TaxableAmount>
      <cbc:TaxAmount currencyID="EUR">7.00</cbc:TaxAmount>
      <cac:TaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>7</cbc:Percent></cac:TaxCategory>
    </cac:TaxSubtotal>
  </cac:TaxTotal>
  <cac:LegalMonetaryTotal>
    <cbc:LineExtensionAmount currencyID="EUR">100.00</cbc:LineExtensionAmount>
    <cbc:TaxExclusiveAmount currencyID="EUR">100.00</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount currencyID="EUR">107.00</cbc:TaxInclusiveAmount>
    <cbc:PayableAmount currencyID="EUR">107.00</cbc:PayableAmount>
  </cac:LegalMonetaryTotal>
  <cac:InvoiceLine><cbc:ID>1</cbc:ID>
    <cbc:LineExtensionAmount currencyID="EUR">100.00</cbc:LineExtensionAmount>
    <cac:Item><cbc:Name>Fahrradreparatur</cbc:Name></cac:Item>
  </cac:InvoiceLine>
</Invoice>
"""


def test_cii_liest_business_terms():
    d = erechnung.rechnungsdaten(cii_xml())
    assert d.syntax == "CII"
    assert d.nummer == "RE-2026-0815"
    assert d.datum == "2026-12-01"
    assert d.verkaeufer == "Muster GmbH"
    assert d.kaeufer == "Max Mustermann"
    assert (d.netto, d.steuer, d.brutto, d.zahlbetrag) == ("100.00", "19.00", "119.00", "119.00")
    assert d.waehrung == "EUR"
    assert d.iban == "DE02120300000000202051"
    assert d.mwst_satz() == "19"
    assert d.positionen == [("Beratung", "60.00"), ("Fahrtkosten", "40.00")]
    assert d.warnungen == []


def test_ubl_liest_business_terms():
    d = erechnung.rechnungsdaten(UBL)
    assert d.syntax == "UBL"
    assert (d.nummer, d.datum, d.verkaeufer, d.kaeufer) == (
        "UBL-4711", "2026-11-30", "Muster Werkstatt GmbH", "Max Mustermann")
    assert (d.netto, d.steuer, d.brutto) == ("100.00", "7.00", "107.00")
    assert d.iban == "DE02120300000000202051"
    assert d.mwst_satz() == "7"
    assert d.positionen == [("Fahrradreparatur", "100.00")]
    assert d.warnungen == []


def test_cent_abweichung_der_positionen_wird_gemeldet():
    d = erechnung.rechnungsdaten(cii_xml(positionen=(("Beratung", "60.00"), ("Fahrtkosten", "40.01"))))
    assert len(d.warnungen) == 1
    assert "100.01" in d.warnungen[0] and "BT-106" in d.warnungen[0]


def test_steuer_und_brutto_abweichung_wird_gemeldet():
    d = erechnung.rechnungsdaten(cii_xml(steuer="19.01", positions_steuer="19.00", brutto="119.00"))
    text = " ".join(d.warnungen)
    assert "BT-110" in text and "BT-112" in text


def test_rundung_je_steuersatz_wird_gemeldet():
    # 19 % auf 100.00 sind 19.00, nicht 18.99
    d = erechnung.rechnungsdaten(cii_xml(steuer="18.99", brutto="118.99"))
    assert any("Rundungsabweichung" in w for w in d.warnungen)


def test_fehlende_waehrung_wird_gemeldet():
    xml = cii_xml().replace(b"<ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>", b"")
    d = erechnung.rechnungsdaten(xml)
    assert any("BT-5" in w for w in d.warnungen)


@pytest.mark.parametrize("xml", [b"", b"kein xml", b"<?xml version='1.0'?><Brief/>",
                                 b"<!DOCTYPE a [<!ENTITY x 'y'>]><Invoice>&x;</Invoice>"])
def test_kein_oder_kaputtes_xml(xml):
    assert erechnung.rechnungsdaten(xml) is None


def test_als_felder():
    felder = erechnung.als_felder(erechnung.rechnungsdaten(cii_xml()))
    assert felder == {"korrespondent": "Muster GmbH", "buchungsdatum": "2026-12-01", "betrag_netto": "100.00",
                      "betrag_brutto": "119.00", "iban": "DE02120300000000202051", "waehrung": "EUR",
                      "mwst_satz": "19"}


def test_metadaten_lesen_fuellt_felder_und_index_geht_vor(tmp_path):
    pfad = zugferd_pdf(tmp_path / "r.pdf")
    meta, daten = erechnung.metadaten_lesen(pfad, index_eintrag=None)
    assert daten.nummer == "RE-2026-0815"
    assert (meta.korrespondent, meta.betrag_brutto, meta.buchungsdatum) == ("Muster GmbH", "119.00", "2026-12-01")

    eintrag = {"metadaten_quelle": "pdfsm", "korrespondent": "Muster", "kategorie": "Rechnungen",
               "steuerjahr": "2026", "notiz": "bezahlt", "schlagwoerter": "Haus"}
    meta, _ = erechnung.metadaten_lesen(pfad, index_eintrag=lambda p: eintrag)
    assert (meta.korrespondent, meta.subject, meta.steuerjahr, meta.notiz) == ("Muster", "Rechnungen", "2026", "bezahlt")
    assert meta.betrag_netto == "100.00"  # nicht im Index: aus der Rechnung

    meta, _ = erechnung.metadaten_lesen(pfad, index_eintrag=lambda p: {**eintrag, "metadaten_quelle": "pdf"})
    assert meta.korrespondent == "Muster GmbH"  # nur Angaben des Nutzers gehen vor


def test_metadaten_lesen_ohne_erechnung_wie_bisher(tmp_path):
    import pymupdf

    pfad = tmp_path / "brief.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(str(pfad))
    doc.close()
    meta, daten = erechnung.metadaten_lesen(pfad, index_eintrag=lambda p: pytest.fail("Index nicht noetig"))
    assert daten is None


def test_suchindex_bekommt_rechnungsdaten(tmp_path):
    from src.search import extract

    pfad = zugferd_pdf(tmp_path / "r.pdf", text="Rechnung")
    erg = extract.pdf_text(str(pfad), 10)
    assert erg["metadaten"]["korrespondent"] == "Muster GmbH"
    assert erg["metadaten"]["betrag"] == "119.00"
    assert erg["metadaten"]["buchungsdatum"] == "2026-12-01"
    text = erg["seiten"][0][2]
    assert text.startswith("Rechnung")
    for wort in ("RE-2026-0815", "Max Mustermann", "DE02120300000000202051", "Fahrtkosten"):
        assert wort in text


def test_detail_panel_zeigt_rechnung_und_warnung(qtbot, monkeypatch, tmp_path):
    from src.utils import config as cfg_mod
    from src.utils.config import Config

    cfg = Config.__new__(Config)
    cfg.config_path = tmp_path / "config.json"
    cfg._config = {}
    cfg.load()
    from src.utils.database import Database
    db = Database(db_path=tmp_path / "panel.db")
    from tests.conftest import patch_singletons
    patch_singletons(monkeypatch, {"get_config": lambda: cfg, "get_database": lambda: db})
    cfg_mod  # noqa: B018 - Modul geladen, patch_singletons ersetzt die Fabrik ueberall

    from src.gui import detail_panel as dp
    monkeypatch.setattr(dp._PdfMetadataReader, "start", lambda self: self.run())
    monkeypatch.setattr(dp.PdfPreviewWidget, "load_pdf", lambda self, path: None)
    panel = dp.DetailPanel()
    qtbot.addWidget(panel)

    pfad = zugferd_pdf(tmp_path / "r.pdf", xml=cii_xml(steuer="18.99", brutto="118.99"))
    panel.set_pdf(pdf_path=pfad, suggestions=[], extracted_text="Rechnung", keywords=["rechnung"],
                  detected_date="2026-12-02")
    assert panel._metadata_inputs["betrag_brutto"].text() == "118.99"
    assert panel._metadata_inputs["iban"].text() == "DE02120300000000202051"
    assert not panel.erechnung_label.isHidden()
    assert "RE-2026-0815" in panel.erechnung_label.text()
    assert "Rundungsabweichung" in panel.erechnung_label.text()
    assert "E-Rechnung" in panel.metadata_group.title()

    brief = tmp_path / "brief.pdf"
    brief.write_bytes(b"%PDF")
    panel.set_pdf(pdf_path=brief, suggestions=[], extracted_text="Brief", keywords=[], detected_date=None)
    assert panel.erechnung_label.isHidden()
