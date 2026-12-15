"""Muster-XRechnungen als reine XML-Dateien fuer Tests (Issue #606, zweiter Teil).

Alle Angaben sind erfunden (Muster Werkstatt GmbH, Max Mustermann). Die CII-Fassung liefert
``tests.helfer_erechnung.cii_xml``.
"""
from __future__ import annotations

UBL_NS = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
GUTSCHRIFT_NS = "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"


def ubl_xml(*, nummer="UBL-2026-042", gutschrift=False, verkaeufer="Muster Werkstatt GmbH",
            position="Fahrradreparatur <Inspektion> & Kette", zusatz="") -> bytes:
    """UBL-Rechnung (oder Gutschrift) mit Anschriften, zwei Positionen, Zahlungsziel und IBAN.

    ``zusatz`` wird als weiteres XML unmittelbar vor den Positionen eingefuegt.
    """
    wurzel, ns, zeile, menge = (("CreditNote", GUTSCHRIFT_NS, "CreditNoteLine", "CreditedQuantity") if gutschrift
                                else ("Invoice", UBL_NS, "InvoiceLine", "InvoicedQuantity"))
    art = ("<cbc:CreditNoteTypeCode>381</cbc:CreditNoteTypeCode>" if gutschrift
           else "<cbc:DueDate>2026-12-28</cbc:DueDate><cbc:InvoiceTypeCode>380</cbc:InvoiceTypeCode>")
    name = position.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<{wurzel} xmlns="{ns}"
  xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
  xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:CustomizationID>urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0</cbc:CustomizationID>
  <cbc:ID>{nummer}</cbc:ID>
  <cbc:IssueDate>2026-11-30</cbc:IssueDate>
  {art}
  <cbc:Note>Vielen Dank für Ihren Auftrag.</cbc:Note>
  <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>
  <cbc:BuyerReference>04011000-12345-06</cbc:BuyerReference>
  <cac:AccountingSupplierParty><cac:Party>
    <cac:PartyName><cbc:Name>Muster Werkstatt</cbc:Name></cac:PartyName>
    <cac:PostalAddress><cbc:StreetName>Musterstraße 1</cbc:StreetName><cbc:CityName>Musterstadt</cbc:CityName>
      <cbc:PostalZone>12345</cbc:PostalZone><cac:Country><cbc:IdentificationCode>DE</cbc:IdentificationCode></cac:Country>
    </cac:PostalAddress>
    <cac:PartyTaxScheme><cbc:CompanyID>DE123456789</cbc:CompanyID>
      <cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>
    <cac:PartyLegalEntity><cbc:RegistrationName>{verkaeufer}</cbc:RegistrationName></cac:PartyLegalEntity>
    <cac:Contact><cbc:Name>Erika Musterfrau</cbc:Name><cbc:Telephone>+49 30 1234567</cbc:Telephone>
      <cbc:ElectronicMail>rechnung@muster-werkstatt.example</cbc:ElectronicMail></cac:Contact>
  </cac:Party></cac:AccountingSupplierParty>
  <cac:AccountingCustomerParty><cac:Party>
    <cac:PostalAddress><cbc:StreetName>Beispielweg 2</cbc:StreetName><cbc:CityName>Beispielhausen</cbc:CityName>
      <cbc:PostalZone>54321</cbc:PostalZone><cac:Country><cbc:IdentificationCode>DE</cbc:IdentificationCode></cac:Country>
    </cac:PostalAddress>
    <cac:PartyLegalEntity><cbc:RegistrationName>Max Mustermann</cbc:RegistrationName></cac:PartyLegalEntity>
  </cac:Party></cac:AccountingCustomerParty>
  <cac:PaymentMeans><cbc:PaymentMeansCode>58</cbc:PaymentMeansCode>
    <cac:PayeeFinancialAccount><cbc:ID>DE02120300000000202051</cbc:ID><cbc:Name>Muster Werkstatt GmbH</cbc:Name>
    </cac:PayeeFinancialAccount>
  </cac:PaymentMeans>
  <cac:PaymentTerms><cbc:Note>Zahlbar binnen 28 Tagen ohne Abzug.</cbc:Note></cac:PaymentTerms>
  <cac:TaxTotal>
    <cbc:TaxAmount currencyID="EUR">26.60</cbc:TaxAmount>
    <cac:TaxSubtotal>
      <cbc:TaxableAmount currencyID="EUR">140.00</cbc:TaxableAmount>
      <cbc:TaxAmount currencyID="EUR">26.60</cbc:TaxAmount>
      <cac:TaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>19</cbc:Percent>
        <cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:TaxCategory>
    </cac:TaxSubtotal>
  </cac:TaxTotal>
  <cac:LegalMonetaryTotal>
    <cbc:LineExtensionAmount currencyID="EUR">140.00</cbc:LineExtensionAmount>
    <cbc:TaxExclusiveAmount currencyID="EUR">140.00</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount currencyID="EUR">166.60</cbc:TaxInclusiveAmount>
    <cbc:PayableAmount currencyID="EUR">166.60</cbc:PayableAmount>
  </cac:LegalMonetaryTotal>
  {zusatz}
  <cac:{zeile}><cbc:ID>1</cbc:ID>
    <cbc:{menge} unitCode="HUR">2</cbc:{menge}>
    <cbc:LineExtensionAmount currencyID="EUR">100.00</cbc:LineExtensionAmount>
    <cac:Item><cbc:Name>{name}</cbc:Name>
      <cac:ClassifiedTaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>19</cbc:Percent>
        <cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:ClassifiedTaxCategory></cac:Item>
    <cac:Price><cbc:PriceAmount currencyID="EUR">50.00</cbc:PriceAmount></cac:Price>
  </cac:{zeile}>
  <cac:{zeile}><cbc:ID>2</cbc:ID>
    <cbc:{menge} unitCode="C62">1</cbc:{menge}>
    <cbc:LineExtensionAmount currencyID="EUR">40.00</cbc:LineExtensionAmount>
    <cac:Item><cbc:Name>Bremsbeläge</cbc:Name>
      <cac:ClassifiedTaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>19</cbc:Percent>
        <cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:ClassifiedTaxCategory></cac:Item>
    <cac:Price><cbc:PriceAmount currencyID="EUR">40.00</cbc:PriceAmount></cac:Price>
  </cac:{zeile}>
</{wurzel}>
""".encode()
