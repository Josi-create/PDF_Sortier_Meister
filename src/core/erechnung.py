"""
E-Rechnungen erkennen und lesen (Issues #601, #606) - Qt-frei.

Eine ZUGFeRD- oder Factur-X-Rechnung ist eine PDF (meist PDF/A-3), in der die
Rechnungsdaten zusaetzlich als XML-Datei stecken (``factur-x.xml``,
``zugferd-invoice.xml``, ``ZUGFeRD-invoice.xml`` oder ``xrechnung.xml``).
Rechtlich massgeblich sind die Daten im XML. Solche Dateien muessen so
aufbewahrt werden, wie sie angekommen sind; das Programm benennt sie deshalb
nur um und verschiebt sie. Seine Angaben (Kategorie, Steuerjahr ...) stehen
dann nur im Suchindex, nicht in der Datei (``pdf_metadata.write_metadata``).
Seiten bearbeiten, Drehen, Zusammenfuegen und Trennen sind gesperrt
(``ErechnungGeschuetzt``).

``rechnungsdaten`` liest die wichtigsten Business Terms nach EN 16931 aus dem
XML (Syntax CII wie bei ZUGFeRD/Factur-X und UBL wie bei XRechnung) und
prueft die Summen auf Cent-Abweichungen (``Rechnungsdaten.warnungen``).
Validiert wird nicht (kein Schematron).

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Optional
from xml.etree import ElementTree as ET

from src.i18n import tr

# Namen der eingebetteten Rechnung, klein geschrieben (ZUGFeRD 1.0, 2.0, 2.1/Factur-X, XRechnung-Profil)
ANLAGE_NAMEN = ("factur-x.xml", "zugferd-invoice.xml", "xrechnung.xml")

MAX_XML_BYTES = 20 * 1024 * 1024  # groessere "Rechnungen" werden nicht gelesen

CENT = Decimal("0.01")


class ErechnungGeschuetzt(Exception):
    """Die Aktion wuerde eine E-Rechnung veraendern."""


def sperrtext() -> str:
    """Begruendung fuer gesperrte Aktionen (Meldung und Tooltip)."""
    return tr("Die PDF ist eine E-Rechnung (ZUGFeRD/Factur-X) und bleibt unverändert: Die Rechnungsdaten "
              "stecken als XML in der Datei und gingen beim Bearbeiten, Drehen, Zusammenfügen oder Trennen "
              "verloren. E-Rechnungen müssen so aufbewahrt werden, wie sie angekommen sind.")


def _passt(name) -> bool:
    return bool(name) and os.path.basename(str(name)).strip().lower() in ANLAGE_NAMEN


# ---------------------------------------------------------------------------------------------- Erkennen

def anlage_pikepdf(pdf) -> Optional[str]:
    """Name der eingebetteten Rechnung einer mit pikepdf geoeffneten PDF, sonst None."""
    try:
        for schluessel, spec in pdf.attachments.items():
            if _passt(schluessel):
                return str(schluessel)
            try:
                if _passt(spec.filename):
                    return str(spec.filename)
            except Exception:  # noqa: BLE001 - kaputte Dateiangabe: naechste
                pass
    except Exception:  # noqa: BLE001 - ohne lesbare Anlagen keine E-Rechnung
        return None
    return None


def anlage_pymupdf(doc) -> Optional[str]:
    """Name der eingebetteten Rechnung einer mit PyMuPDF geoeffneten PDF, sonst None."""
    try:
        namen = doc.embfile_names()
    except Exception:  # noqa: BLE001
        return None
    for name in namen:
        if _passt(name):
            return name
        try:
            info = doc.embfile_info(name)
        except Exception:  # noqa: BLE001
            continue
        if _passt(info.get("ufilename")) or _passt(info.get("filename")):
            return name
    return None


_cache: dict[tuple, Optional[str]] = {}
_cache_sperre = threading.Lock()
_CACHE_HOECHSTENS = 4096


def anlage_name(pfad: Path | str) -> Optional[str]:
    """Name der eingebetteten Rechnung, wenn ``pfad`` eine E-Rechnung ist, sonst None.

    Nur fuer Dateien auf ``.pdf``; das Ergebnis wird je Pfad, Groesse und
    Aenderungszeit gemerkt (Kacheln fragen oft).
    """
    pfad = Path(pfad)
    if pfad.suffix.lower() != ".pdf":
        return None
    try:
        st = pfad.stat()
    except OSError:
        return None
    schluessel = (os.path.normcase(str(pfad)), st.st_size, st.st_mtime_ns)
    with _cache_sperre:
        if schluessel in _cache:
            return _cache[schluessel]
    name = None
    try:
        import pymupdf

        with pymupdf.open(str(pfad)) as doc:
            if not doc.needs_pass:
                name = anlage_pymupdf(doc)
    except Exception:  # noqa: BLE001 - unlesbar: keine E-Rechnung
        name = None
    with _cache_sperre:
        if len(_cache) >= _CACHE_HOECHSTENS:
            _cache.clear()
        _cache[schluessel] = name
    return name


def ist_erechnung(pfad: Path | str) -> bool:
    """True, wenn ``pfad`` eine PDF mit eingebetteter Rechnung (ZUGFeRD, Factur-X, XRechnung) ist."""
    return anlage_name(pfad) is not None


def rechnung_xml(pfad: Path | str) -> Optional[bytes]:
    """Die eingebettete Rechnung als Bytes (unveraendert), sonst None."""
    try:
        import pymupdf

        with pymupdf.open(str(pfad)) as doc:
            if doc.needs_pass:
                return None
            name = anlage_pymupdf(doc)
            if name is None:
                return None
            if doc.embfile_info(name).get("length", 0) > MAX_XML_BYTES:
                return None
            return doc.embfile_get(name)
    except Exception:  # noqa: BLE001
        return None


def pruefen_veraenderbar(pfade) -> None:
    """``ErechnungGeschuetzt``, wenn einer der Pfade eine E-Rechnung ist."""
    for pfad in pfade:
        if ist_erechnung(pfad):
            raise ErechnungGeschuetzt(sperrtext())


# ---------------------------------------------------------------------------------------------- Lesen (#606)

@dataclass
class Rechnungsdaten:
    """Angaben aus dem XML einer E-Rechnung (Business Terms nach EN 16931). Betraege als Text, z. B. "119.00"."""
    syntax: str = ""                   # "CII" oder "UBL"
    nummer: Optional[str] = None       # BT-1
    datum: Optional[str] = None        # BT-2, JJJJ-MM-TT
    verkaeufer: Optional[str] = None   # BT-27 (bzw. BT-44 beim Kaeufer)
    kaeufer: Optional[str] = None      # BT-44
    waehrung: Optional[str] = None     # BT-5
    iban: Optional[str] = None         # BT-84
    summe_positionen: Optional[str] = None  # BT-106
    netto: Optional[str] = None        # BT-109
    steuer: Optional[str] = None       # BT-110
    brutto: Optional[str] = None       # BT-112
    zahlbetrag: Optional[str] = None   # BT-115
    mwst_saetze: list[str] = field(default_factory=list)  # BT-119, z. B. ["19"]
    positionen: list[tuple[str, str]] = field(default_factory=list)  # (BT-153 Name, BT-131 Nettobetrag)
    warnungen: list[str] = field(default_factory=list)

    def mwst_satz(self) -> Optional[str]:
        """Der Steuersatz, wenn die Rechnung genau einen hat."""
        return self.mwst_saetze[0] if len(self.mwst_saetze) == 1 else None

    def suchtext(self) -> str:
        """Kurzer Text mit den Angaben, damit die Suche sie findet."""
        teile = [tr("E-Rechnung")]
        for wert in (self.nummer, self.verkaeufer, self.kaeufer, self.iban):
            if wert:
                teile.append(wert)
        teile.extend(name for name, _ in self.positionen if name)
        return " | ".join(teile)


def _lokal(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _kind(knoten, *namen):
    """Erstes Kind mit dem lokalen Namen ``namen[0]``, darin ``namen[1]`` usw.; sonst None."""
    for name in namen:
        if knoten is None:
            return None
        knoten = next((k for k in knoten if _lokal(k.tag) == name), None)
    return knoten


def _kinder(knoten, name):
    return [] if knoten is None else [k for k in knoten if _lokal(k.tag) == name]


def _text(knoten, *namen) -> Optional[str]:
    k = _kind(knoten, *namen) if namen else knoten
    if k is None or k.text is None:
        return None
    return " ".join(k.text.split()) or None


def _zahl(text) -> Optional[Decimal]:
    if text is None:
        return None
    try:
        return Decimal(str(text).strip())
    except (InvalidOperation, ValueError):
        return None


def _betrag(text) -> Optional[str]:
    """Betrag mit zwei Nachkommastellen (``"119.00"``), unlesbares bleibt wie es ist."""
    wert = _zahl(text)
    if wert is None:
        return text or None
    return str(wert.quantize(CENT, rounding=ROUND_HALF_UP))


def _satz(text) -> Optional[str]:
    wert = _zahl(text)
    if wert is None:
        return None
    wert = wert.normalize()
    return format(wert, "f")


def _datum_cii(text) -> Optional[str]:
    t = (text or "").strip()
    if len(t) == 8 and t.isdigit():
        return f"{t[:4]}-{t[4:6]}-{t[6:]}"
    return t or None


def rechnungsdaten(xml: bytes) -> Optional[Rechnungsdaten]:
    """Liest die Rechnung aus ``xml`` (CII oder UBL); None, wenn es keine ist oder das XML kaputt ist."""
    if not xml or len(xml) > MAX_XML_BYTES or b"<!ENTITY" in xml[:4096]:
        return None  # keine Entitaeten: nichts nachladen, nichts aufblaehen
    try:
        wurzel = ET.fromstring(xml)
    except ET.ParseError:
        return None
    art = _lokal(wurzel.tag)
    if art == "CrossIndustryInvoice":
        daten, roh = _cii(wurzel)
    elif art in ("Invoice", "CreditNote"):
        daten, roh = _ubl(wurzel, art)
    else:
        return None
    _pruefen(daten, **roh)
    return daten


def _cii(wurzel) -> tuple[Rechnungsdaten, dict]:
    d = Rechnungsdaten(syntax="CII")
    dok = _kind(wurzel, "ExchangedDocument")
    d.nummer = _text(dok, "ID")
    d.datum = _datum_cii(_text(dok, "IssueDateTime", "DateTimeString"))
    handel = _kind(wurzel, "SupplyChainTradeTransaction")
    vereinbarung = _kind(handel, "ApplicableHeaderTradeAgreement")
    d.verkaeufer = _text(vereinbarung, "SellerTradeParty", "Name")
    d.kaeufer = _text(vereinbarung, "BuyerTradeParty", "Name")
    abrechnung = _kind(handel, "ApplicableHeaderTradeSettlement")
    d.waehrung = _text(abrechnung, "InvoiceCurrencyCode")
    for zahlung in _kinder(abrechnung, "SpecifiedTradeSettlementPaymentMeans"):
        iban = _text(zahlung, "PayeePartyCreditorFinancialAccount", "IBANID")
        if iban:
            d.iban = iban.replace(" ", "").upper()
            break
    summen = _kind(abrechnung, "SpecifiedTradeSettlementHeaderMonetarySummation")
    d.summe_positionen = _text(summen, "LineTotalAmount")
    d.netto = _text(summen, "TaxBasisTotalAmount")
    # BT-110 steht in der Rechnungswaehrung; ein zweiter Betrag (BT-111) in der Steuerwaehrung
    steuer_betraege = _kinder(summen, "TaxTotalAmount")
    for k in steuer_betraege:
        if not d.waehrung or k.get("currencyID") in (None, d.waehrung):
            d.steuer = _text(k)
            break
    d.brutto = _text(summen, "GrandTotalAmount")
    d.zahlbetrag = _text(summen, "DuePayableAmount")
    nachlass = _zahl(_text(summen, "AllowanceTotalAmount"))
    zuschlag = _zahl(_text(summen, "ChargeTotalAmount"))
    gruppen = []
    for steuer in _kinder(abrechnung, "ApplicableTradeTax"):
        gruppen.append((_zahl(_text(steuer, "BasisAmount")), _zahl(_text(steuer, "CalculatedAmount")),
                        _zahl(_text(steuer, "RateApplicablePercent"))))
    positionen = []
    for pos in _kinder(handel, "IncludedSupplyChainTradeLineItem"):
        name = _text(pos, "SpecifiedTradeProduct", "Name") or ""
        betrag = _text(pos, "SpecifiedLineTradeSettlement", "SpecifiedTradeSettlementLineMonetarySummation",
                       "LineTotalAmount")
        positionen.append((name, betrag))
    return d, _uebernehmen(d, positionen, gruppen, nachlass, zuschlag)


def _ubl(wurzel, art: str) -> tuple[Rechnungsdaten, dict]:
    d = Rechnungsdaten(syntax="UBL")
    d.nummer = _text(wurzel, "ID")
    d.datum = _text(wurzel, "IssueDate")
    d.waehrung = _text(wurzel, "DocumentCurrencyCode")

    def partei(rolle):
        p = _kind(wurzel, rolle, "Party")
        return _text(p, "PartyLegalEntity", "RegistrationName") or _text(p, "PartyName", "Name")

    d.verkaeufer = partei("AccountingSupplierParty")
    d.kaeufer = partei("AccountingCustomerParty")
    for zahlung in _kinder(wurzel, "PaymentMeans"):
        iban = _text(zahlung, "PayeeFinancialAccount", "ID")
        if iban:
            d.iban = iban.replace(" ", "").upper()
            break
    summen = _kind(wurzel, "LegalMonetaryTotal")
    d.summe_positionen = _text(summen, "LineExtensionAmount")
    d.netto = _text(summen, "TaxExclusiveAmount")
    d.brutto = _text(summen, "TaxInclusiveAmount")
    d.zahlbetrag = _text(summen, "PayableAmount")
    nachlass = _zahl(_text(summen, "AllowanceTotalAmount"))
    zuschlag = _zahl(_text(summen, "ChargeTotalAmount"))
    gruppen = []
    for total in _kinder(wurzel, "TaxTotal"):
        betrag = _kind(total, "TaxAmount")
        if d.steuer is None and betrag is not None and (
                not d.waehrung or betrag.get("currencyID") in (None, d.waehrung)):
            d.steuer = _text(betrag)
            for teil in _kinder(total, "TaxSubtotal"):
                gruppen.append((_zahl(_text(teil, "TaxableAmount")), _zahl(_text(teil, "TaxAmount")),
                                _zahl(_text(teil, "TaxCategory", "Percent"))))
    zeile = "InvoiceLine" if art == "Invoice" else "CreditNoteLine"
    positionen = [(_text(pos, "Item", "Name") or "", _text(pos, "LineExtensionAmount"))
                  for pos in _kinder(wurzel, zeile)]
    return d, _uebernehmen(d, positionen, gruppen, nachlass, zuschlag)


def _uebernehmen(d: Rechnungsdaten, positionen, gruppen, nachlass, zuschlag) -> dict:
    """Betraege vereinheitlichen; liefert die Rohwerte fuer ``_pruefen``."""
    d.positionen = [(name, _betrag(betrag) or "") for name, betrag in positionen]
    for feld_name in ("summe_positionen", "netto", "steuer", "brutto", "zahlbetrag"):
        setattr(d, feld_name, _betrag(getattr(d, feld_name)))
    saetze = []
    for _, _, satz in gruppen:
        text = _satz(satz)
        if text is not None and text not in saetze:
            saetze.append(text)
    d.mwst_saetze = saetze
    return {"positionen": [_zahl(b) for _, b in positionen], "gruppen": gruppen,
            "nachlass": nachlass, "zuschlag": zuschlag}


def _geld(wert: Decimal) -> str:
    return str(wert.quantize(CENT, rounding=ROUND_HALF_UP))


def _pruefen(d: Rechnungsdaten, positionen, gruppen, nachlass, zuschlag) -> None:
    """Cent-Abgleich (Hinweis aus #606): Positionen, Steuer und Summen muessen zusammenpassen.

    Gewarnt wird ab einer Abweichung von 0,01. Das ist keine Pruefung nach
    EN 16931 (Schematron), sondern ein Hinweis fuer die Buchhaltung.
    """
    w = d.warnungen
    if not d.waehrung:
        w.append(tr("Die Rechnung nennt keine Währung (BT-5)."))
    roh = positionen
    bt106 = _zahl(d.summe_positionen)
    if roh and all(b is not None for b in roh) and bt106 is not None:
        summe = sum(roh, Decimal(0))
        if abs(summe - bt106) >= CENT:
            w.append(tr("Die Positionen ergeben {summe}, die Rechnung nennt als Summe der Positionen {wert} "
                        "(BT-106).").format(summe=_geld(summe), wert=_geld(bt106)))
    bt109 = _zahl(d.netto)
    if bt106 is not None and bt109 is not None:
        erwartet = bt106 - (nachlass or 0) + (zuschlag or 0)
        if abs(erwartet - bt109) >= CENT:
            w.append(tr("Summe der Positionen mit Nachlässen und Zuschlägen ergibt {summe}, die Rechnung nennt "
                        "netto {wert} (BT-109).").format(summe=_geld(erwartet), wert=_geld(bt109)))
    bt110 = _zahl(d.steuer)
    steuern = [s for _, s, _ in gruppen]
    if gruppen and bt110 is not None and all(s is not None for s in steuern):
        summe = sum(steuern, Decimal(0))
        if abs(summe - bt110) >= CENT:
            w.append(tr("Die Steuerbeträge je Steuersatz ergeben {summe}, die Rechnung nennt als Steuer {wert} "
                        "(BT-110).").format(summe=_geld(summe), wert=_geld(bt110)))
    for basis, steuer, satz in gruppen:
        if None in (basis, steuer, satz):
            continue
        erwartet = (basis * satz / 100).quantize(CENT, rounding=ROUND_HALF_UP)
        if abs(erwartet - steuer) >= CENT:
            w.append(tr("{satz} % auf {basis} ergeben {erwartet}, die Rechnung nennt {steuer} "
                        "(Rundungsabweichung).").format(satz=_satz(satz), basis=_geld(basis),
                                                        erwartet=_geld(erwartet), steuer=_geld(steuer)))
    bt112 = _zahl(d.brutto)
    if bt109 is not None and bt110 is not None and bt112 is not None and abs(bt109 + bt110 - bt112) >= CENT:
        w.append(tr("Netto {netto} und Steuer {steuer} ergeben {summe}, die Rechnung nennt brutto {brutto} "
                    "(BT-112).").format(netto=_geld(bt109), steuer=_geld(bt110), summe=_geld(bt109 + bt110),
                                        brutto=_geld(bt112)))


def daten_der_datei(pfad: Path | str) -> Optional[Rechnungsdaten]:
    """Rechnungsdaten der eingebetteten Rechnung von ``pfad``; None ohne E-Rechnung oder bei kaputtem XML.

    Ist ``pfad`` selbst eine reine XRechnung (.xml, zweiter Teil von #606), kommen die Daten aus ihr.
    """
    if Path(pfad).suffix.lower() == ".xml":
        from src.core.xrechnung_ansicht import ist_xrechnung_datei

        if not ist_xrechnung_datei(pfad):
            return None
        try:
            return rechnungsdaten(Path(pfad).read_bytes())
        except OSError:
            return None
    if not ist_erechnung(pfad):
        return None
    xml = rechnung_xml(pfad)
    return rechnungsdaten(xml) if xml else None


def als_felder(daten: Rechnungsdaten) -> dict:
    """Felder des Detail-Panels (Schluessel wie ``PDFMetadata``) aus den Rechnungsdaten; nur gefuellte."""
    felder = {
        "korrespondent": daten.verkaeufer,
        "buchungsdatum": daten.datum if daten.datum and len(daten.datum) == 10 else None,
        "betrag_netto": daten.netto,
        "betrag_brutto": daten.brutto,
        "iban": daten.iban,
        "waehrung": daten.waehrung,
        "mwst_satz": daten.mwst_satz(),
    }
    return {k: v for k, v in felder.items() if v}


# Felder des Suchindex (Quelle "pdfsm", vom Nutzer beim Ablegen gespeichert) -> PDFMetadata
_INDEX_FELDER = {
    "korrespondent": "korrespondent", "kategorie": "subject", "steuerjahr": "steuerjahr",
    "buchungsdatum": "buchungsdatum", "betrag": "betrag_brutto", "zusammenfassung": "description", "notiz": "notiz",
    "frist": "frist", "frist_text": "frist_text", "standort": "standort",
    "wiedervorlage": "wiedervorlage", "wiedervorlage_notiz": "wiedervorlage_notiz",
}


def _index_eintrag(pfad: Path) -> Optional[dict]:
    """Eintrag des Suchindex fuer ``pfad`` (dort stehen die Angaben einer E-Rechnung); None ohne Index."""
    try:
        from src.utils.database import get_database

        return get_database().suchindex.dokument_nach_pfad(str(pfad))
    except Exception:  # noqa: BLE001 - ohne Suchindex nur die Rechnung selbst
        return None


def keywords_stand(pfad: Path | str) -> Optional[str]:
    """Stichwoerter und Schlagwoerter einer E-Rechnung, wie sie gelten (Issue #613).

    Die Datei bleibt unveraendert, also steht der Stand im Suchindex; ohne
    Eintrag dort gilt ``pdf:Keywords`` der Datei.
    """
    from src.core.pdf_metadata import read_metadata

    eintrag = _index_eintrag(Path(pfad))
    if eintrag is not None:
        return eintrag.get("schlagwoerter") or None
    meta = read_metadata(Path(pfad))
    return meta.keywords if meta else None


def metadaten_lesen(pfad: Path | str, index_eintrag=_index_eintrag):
    """Wie ``pdf_metadata.read_metadata``; bei einer E-Rechnung ergaenzt um ihre Angaben.

    Liefert ``(PDFMetadata | None, Rechnungsdaten | None)``. Bei einer E-Rechnung
    gilt: Was der Nutzer gespeichert hat (Suchindex), geht vor; dann, was in der
    Datei steht; die Luecken fuellt die eingebettete Rechnung (Absender, Datum,
    Betraege, IBAN, Waehrung, Steuersatz) - statt sie per Texterkennung oder KI
    zu raten. ``index_eintrag`` ist fuer Tests austauschbar.
    """
    from src.core import schlagwoerter as schlagwort_regeln
    from src.core.pdf_metadata import PDFMetadata, read_metadata

    pfad = Path(pfad)
    meta = read_metadata(pfad)
    daten = daten_der_datei(pfad)
    if daten is None:
        if ist_erechnung(pfad):  # kaputtes XML: trotzdem als E-Rechnung kenntlich
            daten = Rechnungsdaten(warnungen=[tr("Die eingebettete Rechnung ließ sich nicht lesen.")])
        else:
            return meta, None
    meta = meta or PDFMetadata()
    for feld_name, wert in als_felder(daten).items():
        if not getattr(meta, feld_name, None):
            setattr(meta, feld_name, wert)
    eintrag = index_eintrag(pfad) if index_eintrag else None
    if eintrag and eintrag.get("metadaten_quelle") == "pdfsm":
        for spalte, feld_name in _INDEX_FELDER.items():
            if eintrag.get(spalte):
                setattr(meta, feld_name, str(eintrag[spalte]))
        if eintrag.get("schlagwoerter"):
            meta.schlagwoerter = schlagwort_regeln.als_text(
                schlagwort_regeln.eigene(eintrag["schlagwoerter"])) or meta.schlagwoerter
    return meta, daten
