"""Muster-E-Rechnungen fuer Tests (Issues #601, #606).

Alle Angaben sind erfunden (Max Mustermann, Muster GmbH). Die PDF ist eine ZUGFeRD/Factur-X-Rechnung
im Aufbau einer PDF/A-3: Rechnung als eingebettete Datei ``factur-x.xml`` mit ``/AFRelationship``,
Verweis im ``/AF`` des Katalogs und XMP mit ``pdfaid:part=3`` samt Factur-X-Erweiterungsschema.
Ein Farbprofil (OutputIntent) fehlt; fuer die Pruefung, ob PDFSM Anlage, Kennung und Schema-
Angaben erhaelt, reicht der Aufbau.
"""
from __future__ import annotations

from pathlib import Path

CII_NS = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"


def cii_xml(*, nummer="RE-2026-0815", datum="20261201", verkaeufer="Muster GmbH",
            kaeufer="Max Mustermann", netto="100.00", steuer="19.00", brutto="119.00",
            iban="DE02120300000000202051", waehrung="EUR", satz="19.00",
            positionen=(("Beratung", "60.00"), ("Fahrtkosten", "40.00")),
            positions_steuer=None) -> bytes:
    """Kleine CII-Rechnung (EN 16931). ``positions_steuer``: eigener Betrag fuer die Steuer je Satz."""
    zeilen = []
    for i, (name, betrag) in enumerate(positionen, start=1):
        zeilen.append(f"""
    <ram:IncludedSupplyChainTradeLineItem>
      <ram:AssociatedDocumentLineDocument><ram:LineID>{i}</ram:LineID></ram:AssociatedDocumentLineDocument>
      <ram:SpecifiedTradeProduct><ram:Name>{name}</ram:Name></ram:SpecifiedTradeProduct>
      <ram:SpecifiedLineTradeSettlement>
        <ram:ApplicableTradeTax><ram:TypeCode>VAT</ram:TypeCode><ram:CategoryCode>S</ram:CategoryCode>
          <ram:RateApplicablePercent>{satz}</ram:RateApplicablePercent></ram:ApplicableTradeTax>
        <ram:SpecifiedTradeSettlementLineMonetarySummation>
          <ram:LineTotalAmount>{betrag}</ram:LineTotalAmount>
        </ram:SpecifiedTradeSettlementLineMonetarySummation>
      </ram:SpecifiedLineTradeSettlement>
    </ram:IncludedSupplyChainTradeLineItem>""")
    steuer_satz = positions_steuer if positions_steuer is not None else steuer
    text = f"""<?xml version="1.0" encoding="UTF-8"?>
<rsm:CrossIndustryInvoice xmlns:rsm="{CII_NS}"
  xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
  xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100">
  <rsm:ExchangedDocumentContext>
    <ram:GuidelineSpecifiedDocumentContextParameter>
      <ram:ID>urn:cen.eu:en16931:2017</ram:ID>
    </ram:GuidelineSpecifiedDocumentContextParameter>
  </rsm:ExchangedDocumentContext>
  <rsm:ExchangedDocument>
    <ram:ID>{nummer}</ram:ID>
    <ram:TypeCode>380</ram:TypeCode>
    <ram:IssueDateTime><udt:DateTimeString format="102">{datum}</udt:DateTimeString></ram:IssueDateTime>
  </rsm:ExchangedDocument>
  <rsm:SupplyChainTradeTransaction>{''.join(zeilen)}
    <ram:ApplicableHeaderTradeAgreement>
      <ram:SellerTradeParty><ram:Name>{verkaeufer}</ram:Name></ram:SellerTradeParty>
      <ram:BuyerTradeParty><ram:Name>{kaeufer}</ram:Name></ram:BuyerTradeParty>
    </ram:ApplicableHeaderTradeAgreement>
    <ram:ApplicableHeaderTradeDelivery/>
    <ram:ApplicableHeaderTradeSettlement>
      <ram:InvoiceCurrencyCode>{waehrung}</ram:InvoiceCurrencyCode>
      <ram:SpecifiedTradeSettlementPaymentMeans>
        <ram:TypeCode>58</ram:TypeCode>
        <ram:PayeePartyCreditorFinancialAccount><ram:IBANID>{iban}</ram:IBANID></ram:PayeePartyCreditorFinancialAccount>
      </ram:SpecifiedTradeSettlementPaymentMeans>
      <ram:ApplicableTradeTax>
        <ram:CalculatedAmount>{steuer_satz}</ram:CalculatedAmount>
        <ram:TypeCode>VAT</ram:TypeCode>
        <ram:BasisAmount>{netto}</ram:BasisAmount>
        <ram:CategoryCode>S</ram:CategoryCode>
        <ram:RateApplicablePercent>{satz}</ram:RateApplicablePercent>
      </ram:ApplicableTradeTax>
      <ram:SpecifiedTradeSettlementHeaderMonetarySummation>
        <ram:LineTotalAmount>{netto}</ram:LineTotalAmount>
        <ram:TaxBasisTotalAmount>{netto}</ram:TaxBasisTotalAmount>
        <ram:TaxTotalAmount currencyID="{waehrung}">{steuer}</ram:TaxTotalAmount>
        <ram:GrandTotalAmount>{brutto}</ram:GrandTotalAmount>
        <ram:DuePayableAmount>{brutto}</ram:DuePayableAmount>
      </ram:SpecifiedTradeSettlementHeaderMonetarySummation>
    </ram:ApplicableHeaderTradeSettlement>
  </rsm:SupplyChainTradeTransaction>
</rsm:CrossIndustryInvoice>
"""
    return text.encode("utf-8")


_XMP = """<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">
   <pdfaid:part>3</pdfaid:part>
   <pdfaid:conformance>B</pdfaid:conformance>
  </rdf:Description>
  <rdf:Description rdf:about="" xmlns:fx="urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#">
   <fx:DocumentType>INVOICE</fx:DocumentType>
   <fx:DocumentFileName>{name}</fx:DocumentFileName>
   <fx:Version>1.0</fx:Version>
   <fx:ConformanceLevel>EN 16931</fx:ConformanceLevel>
  </rdf:Description>
  <rdf:Description rdf:about="" xmlns:pdfaExtension="http://www.aiim.org/pdfa/ns/extension/"
    xmlns:pdfaSchema="http://www.aiim.org/pdfa/ns/schema#" xmlns:pdfaProperty="http://www.aiim.org/pdfa/ns/property#">
   <pdfaExtension:schemas><rdf:Bag><rdf:li rdf:parseType="Resource">
    <pdfaSchema:schema>Factur-X PDFA Extension Schema</pdfaSchema:schema>
    <pdfaSchema:namespaceURI>urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#</pdfaSchema:namespaceURI>
    <pdfaSchema:prefix>fx</pdfaSchema:prefix>
   </rdf:li></rdf:Bag></pdfaExtension:schemas>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""


def zugferd_pdf(ziel: Path, xml: bytes | None = None, name: str = "factur-x.xml",
                text: str = "Rechnung RE-2026-0815 - Muster GmbH an Max Mustermann") -> Path:
    """Schreibt eine ZUGFeRD/Factur-X-PDF mit eingebetteter Rechnung nach ``ziel``."""
    import pikepdf
    import pymupdf

    xml = cii_xml() if xml is None else xml
    doc = pymupdf.open()
    seite = doc.new_page()
    seite.insert_text((72, 72), text)
    roh = doc.tobytes()
    doc.close()

    import io
    pdf = pikepdf.open(io.BytesIO(roh))
    spec = pikepdf.AttachedFileSpec(pdf, xml, filename=name, mime_type="text/xml",
                                    description="Factur-X Invoice",
                                    relationship=pikepdf.Name.Alternative)
    pdf.attachments[name] = spec
    pdf.Root.AF = pikepdf.Array([pdf.Root.Names.EmbeddedFiles.Names[1]])
    xmp = pikepdf.Stream(pdf, _XMP.format(name=name).encode("utf-8"))
    xmp.Type = pikepdf.Name.Metadata
    xmp.Subtype = pikepdf.Name.XML
    pdf.Root.Metadata = xmp
    ziel = Path(ziel)
    pdf.save(ziel)
    pdf.close()
    return ziel
