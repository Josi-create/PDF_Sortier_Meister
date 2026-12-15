"""Issue #606 (zweiter Teil): lesbare Ansicht fuer reine XRechnung-XML-Dateien, UBL und CII.

Alle Angaben sind erfunden. Tests mit ``braucht_saxon`` laufen nur, wenn das Paket ``saxonche``
installiert ist (steht in requirements.txt). Es wird hier bewusst nicht importiert: SaxonC haengt
an dem Thread, der es benutzt (siehe ``xrechnung_ansicht``).
"""
from __future__ import annotations

import threading
from pathlib import Path
from xml.etree import ElementTree as ET

import pymupdf
import pytest

from src import i18n
from src.core import erechnung
from src.core import office_convert as oc
from src.core import office_vorschau as ov
from src.core import xrechnung_ansicht as xa
from src.search import office
from src.search.indexer import Indexer
from src.search.suchindex import Suchindex
from tests import helfer_suche as h
from tests.helfer_erechnung import cii_xml
from tests.helfer_xrechnung import ubl_xml

braucht_saxon = pytest.mark.skipif(not xa.saxon_verfuegbar(), reason="saxonche ist nicht installiert")


def _datei(ordner: Path, name: str, inhalt: bytes) -> Path:
    pfad = ordner / name
    pfad.write_bytes(inhalt)
    return pfad


def _text(pdf: Path) -> str:
    with pymupdf.open(str(pdf)) as doc:
        return "\n".join(seite.get_text() for seite in doc)


@pytest.fixture
def deutsch():
    vorher = i18n.current_language()
    i18n.set_language("de")
    yield
    i18n.set_language(vorher)


# --------------------------------------------------------------------------- Erkennen

def test_erkennt_ubl_gutschrift_und_cii(tmp_path):
    assert xa.art_der_rechnung(_datei(tmp_path, "Rechnung März.xml", ubl_xml())) == "UBL"
    assert xa.art_der_rechnung(_datei(tmp_path, "Gutschrift.XML", ubl_xml(gutschrift=True))) == "UBL"
    assert xa.art_der_rechnung(_datei(tmp_path, "cii.xml", cii_xml())) == "CII"
    # UTF-16 mit BOM (so speichert mancher Editor)
    utf16 = ubl_xml().decode("utf-8").replace('encoding="UTF-8"', 'encoding="UTF-16"').encode("utf-16")
    assert xa.art_der_rechnung(_datei(tmp_path, "utf16.xml", utf16)) == "UBL"


@pytest.mark.parametrize("name, inhalt", [
    ("brief.xml", b"<?xml version='1.0'?><Brief><Invoice/></Brief>"),
    ("ohne-namensraum.xml", b"<Invoice><ID>1</ID></Invoice>"),
    ("fremd.xml", b"<Invoice xmlns='urn:example:anderes'/>"),
    ("kaputt.xml", b"<Invoice xmlns='urn:oasis:names:specification:ubl:schema:xsd:Invoice-2'"),
    ("leer.xml", b""),
    ("kein.xml", b"%PDF-1.4"),
    ("doctype.xml", b"<!DOCTYPE Invoice [<!ENTITY x 'y'>]>"
                    b"<Invoice xmlns='urn:oasis:names:specification:ubl:schema:xsd:Invoice-2'>&x;</Invoice>"),
])
def test_andere_xml_ist_keine_rechnung(tmp_path, name, inhalt):
    pfad = _datei(tmp_path, name, inhalt)
    assert xa.art_der_rechnung(pfad) is None
    assert not oc.ist_office_datei(pfad) and not oc.ist_sortierbar(pfad)


def test_nur_die_endung_xml_wird_gelesen(tmp_path):
    assert xa.art_der_rechnung(_datei(tmp_path, "rechnung.txt", ubl_xml())) is None
    assert xa.art_der_rechnung(tmp_path / "fehlt.xml") is None


def test_xrechnung_ist_sortierbar_und_behaelt_endung(tmp_path):
    pfad = _datei(tmp_path, "r.xml", ubl_xml())
    assert oc.ist_xrechnung(pfad) and oc.ist_office_datei(pfad) and oc.ist_sortierbar(pfad)
    assert ".xml" in oc.sortierbare_endungen() and ".xml" not in oc.OFFICE_ENDUNGEN
    assert oc.endung_tauschen("2026-11-30_Rechnung.pdf", ".xml") == "2026-11-30_Rechnung.xml"


def test_scan_ordner_zeigt_nur_rechnungen(tmp_path):
    from src.core.file_manager import FileManager

    _datei(tmp_path, "Rechnung.xml", ubl_xml())
    _datei(tmp_path, "cii.xml", cii_xml())
    _datei(tmp_path, "einstellungen.xml", b"<config><a/></config>")
    fm = FileManager.__new__(FileManager)
    fm._scan_folder = tmp_path
    assert [p.name for p in fm.get_office_files()] == ["cii.xml", "Rechnung.xml"]


def test_nach_aenderung_wird_neu_gelesen(tmp_path):
    import os

    pfad = _datei(tmp_path, "r.xml", b"<config/>")
    assert xa.art_der_rechnung(pfad) is None
    pfad.write_bytes(ubl_xml())
    st = pfad.stat()
    os.utime(pfad, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))
    assert xa.art_der_rechnung(pfad) == "UBL"


# --------------------------------------------------------------------------- KoSIT-Ansicht lesen (ohne Saxon)

ANSICHT = """<html><head><title>XRechnung</title><style>.x{}</style><script>alert(1)</script></head><body>
<form><div><button aria-controls="uebersicht" onclick="show(this)"><span>Übersicht</span></button>
<button aria-controls="anlagen"><span>Anlagen</span></button></div></form>
<div id="uebersicht" role="tabpanel"><noscript><div>ohne JavaScript</div></noscript>
 <div class="haftungausschluss">Keine Haftung.</div>
 <div class="box"><div class="BG-7 boxtitel" role="heading" aria-level="2">Käufer</div>
  <div class="boxtabelle"><div class="boxzeile"><div class="boxdaten legende">Name:
     </div><div class="BT-44 boxdaten wert">Max   Mustermann</div></div>
   <div class="boxzeile"><div class="boxdaten legende">Telefon:</div><div class="boxdaten wert"></div></div>
  </div></div>
 <div class="box"><div class="boxtitel">Lieferung</div>
  <div class="boxtabelle"><div class="boxzeile"><div class="boxdaten legende">Ort:</div><div class="boxdaten wert"/></div></div></div>
 <div class="box"><div class="boxtitel">Summen</div>
  <div class="rechnungsZeile"><div class="boxdaten">Gesamt</div><div class="boxdaten">netto</div><div class="boxdaten">100,00</div></div>
  <div class="rechnungsZeile"><div class="boxdaten">Nachlass</div><div class="boxdaten">netto</div><div class="boxdaten"></div></div>
  <div class="rechnungsZeile"><div class="boxdaten">Satz</div><div class="boxdaten">%</div></div>
  <div class="grund"><div role="listitem">Grund: <span data-title="BT-120" class="bold">Kleinunternehmer</span></div>
   <div role="listitem">Kennung: <span data-title="BT-121"></span></div></div></div>
</div>
<div id="anlagen" role="tabpanel"><div class="haftungausschluss">Keine Haftung.</div>
 <div class="box"><div class="boxtitel">Anlagen</div></div></div>
</body></html>"""


def test_ansicht_wird_zu_ueberschriften_und_zeilen():
    assert xa._eintraege(ET.fromstring(ANSICHT)) == [
        ("h", 1, "Übersicht"),
        ("h", 2, "Käufer"), ("z", ["Name:", "Max Mustermann"]),
        ("h", 2, "Summen"), ("z", ["Gesamt", "netto", "100,00"]), ("z", ["Grund:", "Kleinunternehmer"]),
        ("z", ["Keine Haftung."]),
    ]


def test_setzer_bricht_um_und_ersetzt_unbekannte_zeichen(tmp_path):
    ziel = tmp_path / "a.pdf"
    eintraege = [("h", 1, "Übersicht")] + [("z", [f"Bezeichnung {i}:", "Wert " + "sehr lang " * 30]) for i in range(60)]
    eintraege.append(("z", ["Kennung:", "X" * 400 + " \u4e2d\u6587 \x07"]))
    seiten = xa._pdf_setzen(eintraege, "Titel", "Hinweis", ["Warnung 1"], ziel)
    assert seiten > 1
    with pymupdf.open(str(ziel)) as doc:
        assert doc.page_count == seiten and doc.metadata["title"] == "Titel"
        for seite in doc:
            for x0, y0, x1, y1, *_ in seite.get_text("words"):
                assert 49 <= x0 and x1 <= 546 and 49 <= y0 and y1 <= 842 - 30
        text = "".join(s.get_text() for s in doc)
    assert "Bezeichnung 59:" in text and "??" in text and f"{seiten} / {seiten}" in text


# --------------------------------------------------------------------------- Ansicht als PDF (mit Saxon)

@braucht_saxon
def test_ansicht_ubl(tmp_path, deutsch):
    quelle = _datei(tmp_path, "Rechnung Bäckerei.xml", ubl_xml())
    vorher = quelle.read_bytes()
    ziel = tmp_path / "ansicht.pdf"
    assert xa.ansicht_pdf(quelle, ziel) >= 1
    text = _text(ziel)
    for erwartet in ("Ansicht der E-Rechnung Rechnung Bäckerei.xml", "Maßgeblich ist allein die XML-Datei",
                     "Schreibweise UBL", "UBL-2026-042", "Muster Werkstatt GmbH", "Max Mustermann", "Musterstraße 1",
                     "Fahrradreparatur <Inspektion> & Kette", "Bremsbeläge", "166,60", "DE02120300000000202051",
                     "Zahlbar binnen 28 Tagen ohne Abzug.", "Vielen Dank für Ihren Auftrag."):
        assert erwartet in text, erwartet
    assert "Telefon:" in text and "Bundesland" not in text  # leere Felder der KoSIT-Ansicht entfallen
    assert quelle.read_bytes() == vorher


@braucht_saxon
def test_ansicht_cii_und_gutschrift(tmp_path, deutsch):
    cii = tmp_path / "cii.pdf"
    xa.ansicht_pdf(_datei(tmp_path, "cii.xml", cii_xml()), cii)
    text = _text(cii)
    for erwartet in ("Schreibweise CII", "RE-2026-0815", "Muster GmbH", "Beratung", "Fahrtkosten", "119,00"):
        assert erwartet in text, erwartet
    gut = tmp_path / "gut.pdf"
    xa.ansicht_pdf(_datei(tmp_path, "gut.xml", ubl_xml(gutschrift=True, nummer="GS-7")), gut)
    assert "GS-7" in _text(gut) and "Bremsbeläge" in _text(gut)


@braucht_saxon
def test_ansicht_auf_englisch(tmp_path):
    vorher = i18n.current_language()
    i18n.set_language("en")
    try:
        ziel = tmp_path / "en.pdf"
        xa.ansicht_pdf(_datei(tmp_path, "r.xml", ubl_xml()), ziel)
        assert "Invoice number" in _text(ziel) and "Rechnungsnummer" not in _text(ziel)
    finally:
        i18n.set_language(vorher)


@braucht_saxon
def test_cent_warnung_steht_in_der_ansicht(tmp_path, deutsch):
    ziel = tmp_path / "w.pdf"
    xa.ansicht_pdf(_datei(tmp_path, "w.xml", cii_xml(steuer="18.99", brutto="118.99")), ziel)
    assert "Rundungsabweichung" in _text(ziel)


@braucht_saxon
def test_nichts_aktives_aus_der_rechnung_im_pdf(tmp_path, deutsch):
    """Hinweis aus #606: Verweise und Skripte aus Rechnung oder KoSIT-Ansicht kommen nicht ins PDF."""
    zusatz = """<cac:AdditionalDocumentReference><cbc:ID>Anlage-1</cbc:ID>
      <cbc:DocumentDescription>&lt;script&gt;alert(1)&lt;/script&gt;</cbc:DocumentDescription>
      <cac:Attachment><cac:ExternalReference><cbc:URI>https://beispiel.example/anlage?x=1</cbc:URI>
      </cac:ExternalReference></cac:Attachment></cac:AdditionalDocumentReference>"""
    # KoSIT erwartet die Anlage vor den Parteien; an dieser Stelle steht sie im Muster nach den Summen.
    xml = ubl_xml(position='<img src=x onerror="alert(2)">').decode("utf-8")
    xml = xml.replace("<cac:AccountingSupplierParty>", zusatz + "<cac:AccountingSupplierParty>").encode("utf-8")
    ziel = tmp_path / "s.pdf"
    xa.ansicht_pdf(_datei(tmp_path, "s.xml", xml), ziel)
    with pymupdf.open(str(ziel)) as doc:
        assert all(not seite.get_links() and not list(seite.annots()) for seite in doc)
        assert not doc.embfile_names() and "/JavaScript" not in "".join(
            doc.xref_object(x) for x in range(1, doc.xref_length()))
    text = _text(ziel)
    assert '<img src=x onerror="alert(2)">' in text and "<script>alert(1)</script>" in text  # nur als Text
    assert "https://beispiel.example/anlage?x=1" in text


@braucht_saxon
def test_aus_verschiedenen_threads(tmp_path, deutsch):
    """SaxonC haengt am Thread; die Ansicht muss aus jedem Thread und mehrfach gehen."""
    quelle = _datei(tmp_path, "r.xml", ubl_xml())
    fehler = []

    def lauf(i):
        try:
            xa.ansicht_pdf(quelle, tmp_path / f"t{i}.pdf")
        except Exception as e:  # noqa: BLE001
            fehler.append(e)

    xa.ansicht_pdf(quelle, tmp_path / "haupt.pdf")
    threads = [threading.Thread(target=lauf, args=(i,)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not fehler and all("UBL-2026-042" in _text(tmp_path / f"t{i}.pdf") for i in range(3))


@braucht_saxon
def test_saxon_fehler_kommt_als_text_ohne_saxon_objekte():
    """Ein Fehler aus SaxonC darf keine Saxon-Objekte in den aufrufenden Thread tragen (sonst beendet
    deren Freigabe dort das ganze Programm - ausprobiert: Fatal error beim Aufraeumen)."""
    import gc

    with pytest.raises(ValueError) as info:
        xa._im_saxon_thread(xa._kosit, "<a><b></a>", "ubl-invoice-xr.xsl", "de")
    assert info.value.__cause__ is None and info.value.__context__ is None
    del info
    gc.collect()


@braucht_saxon
def test_fast_leere_rechnung_stuerzt_nicht_ab(tmp_path, deutsch):
    leer = ubl_xml().decode("utf-8")
    leer = leer[:leer.index("<cbc:CustomizationID>")] + "<cbc:ID>NUR-NUMMER</cbc:ID></Invoice>"
    ziel = tmp_path / "l.pdf"
    try:
        xa.ansicht_pdf(_datei(tmp_path, "leer.xml", leer.encode("utf-8")), ziel)
    except oc.UmwandlungFehler:
        assert not ziel.exists()
    else:
        assert "NUR-NUMMER" in _text(ziel)


def test_keine_rechnung_und_doctype_werden_abgelehnt(tmp_path, deutsch):
    with pytest.raises(oc.UmwandlungFehler, match="keine XRechnung"):
        xa.ansicht_pdf(_datei(tmp_path, "b.xml", b"<Brief/>"), tmp_path / "b.pdf")
    boese = (b"<!DOCTYPE Invoice [<!ENTITY x SYSTEM 'file:///C:/Windows/win.ini'>]>"
             b"<Invoice xmlns='urn:oasis:names:specification:ubl:schema:xsd:Invoice-2'>&x;</Invoice>")
    with pytest.raises(oc.UmwandlungFehler, match="nicht lesen"):
        xa.ansicht_pdf(_datei(tmp_path, "d.xml", boese), tmp_path / "d.pdf")
    tief = (b"<Invoice xmlns='urn:oasis:names:specification:ubl:schema:xsd:Invoice-2'>"
            + b"<a>" * 200 + b"</a>" * 200 + b"</Invoice>")
    with pytest.raises(oc.UmwandlungFehler, match="nicht lesen"):
        xa.ansicht_pdf(_datei(tmp_path, "t.xml", tief), tmp_path / "t.pdf")
    assert not list(tmp_path.glob("*.pdf"))


def test_ohne_saxonche_klare_meldung(tmp_path, monkeypatch, deutsch):
    monkeypatch.setattr(xa, "saxon_verfuegbar", lambda: False)
    quelle = _datei(tmp_path, "r.xml", ubl_xml())
    assert oc.ist_sortierbar(quelle)  # ablegen geht weiter
    assert not oc.umwandler_verfuegbar(".xml")
    with pytest.raises(oc.KeinUmwandlerGefunden, match="saxonche"):
        oc.umwandeln(quelle)
    with pytest.raises(oc.KeinUmwandlerGefunden, match="bleibt unverändert"):
        ov.vorschau_pdf(quelle, cache_dir=tmp_path / "cache")
    assert not list(tmp_path.glob("*.pdf")) and not list((tmp_path / "cache").glob("*.pdf"))


def test_saxon_verfuegbar_laedt_das_paket_nicht(monkeypatch):
    import importlib.util
    import sys

    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    assert xa.saxon_verfuegbar() is False
    monkeypatch.undo()
    schon_geladen = "saxonche" in sys.modules
    xa.saxon_verfuegbar()
    assert ("saxonche" in sys.modules) == schon_geladen


# --------------------------------------------------------------------------- umwandeln / Vorschau

@braucht_saxon
def test_umwandeln_legt_ansicht_daneben_und_ueberschreibt_nichts(tmp_path, deutsch):
    quelle = _datei(tmp_path, "Rechnung 42.xml", ubl_xml())
    vorher = quelle.read_bytes()
    erg = oc.umwandeln(quelle, pdfa=True)
    assert erg.pdf == tmp_path / "Rechnung 42 (Ansicht).pdf" and erg.pdf.exists()
    assert erg.werkzeug == xa.WERKZEUG and not erg.pdfa and any("kein PDF/A" in t for t in erg.hinweise)
    zweite = oc.umwandeln(quelle)
    assert zweite.pdf == tmp_path / "Rechnung 42 (Ansicht) (1).pdf"
    assert quelle.read_bytes() == vorher
    assert oc.umwandler_verfuegbar(".xml")


@braucht_saxon
def test_vorschau_pdf_aus_dem_cache(tmp_path, deutsch):
    quelle = _datei(tmp_path, "r.xml", cii_xml())
    cache = tmp_path / "cache"
    pdf = ov.vorschau_pdf(quelle, cache_dir=cache)
    assert pdf.parent == cache and "RE-2026-0815" in _text(pdf)
    assert ov.vorschau_pdf(quelle, cache_dir=cache) == pdf
    assert not list(tmp_path.glob("*.pdf"))  # neben der Rechnung entsteht nichts


def test_umwandeln_fehlende_datei(tmp_path):
    with pytest.raises(oc.UmwandlungFehler):
        oc.umwandeln(tmp_path / "fehlt.xml")


# --------------------------------------------------------------------------- Text, Felder, Suche

def test_text_fuer_kachel_und_vorschlag(tmp_path, deutsch):
    pfad = _datei(tmp_path, "r.xml", ubl_xml())
    erg = office.office_text(str(pfad), "xml")
    text = erg["seiten"][0][2]
    assert erg["status"] == "text"
    for erwartet in ("E-Rechnung UBL-2026-042", "Verkäufer: Muster Werkstatt GmbH", "Käufer: Max Mustermann",
                     "Bremsbeläge 40.00", "Brutto: 166.60 EUR", "IBAN: DE02120300000000202051"):
        assert erwartet in text, erwartet
    assert ov.erste_zeilen(pfad)[0] == "E-Rechnung UBL-2026-042"
    assert office.office_text(str(_datei(tmp_path, "b.xml", b"<Brief/>")), "xml")["status"] == "leer"


def test_felder_kommen_aus_der_xml(tmp_path):
    pfad = _datei(tmp_path, "r.xml", ubl_xml())
    meta, daten = erechnung.metadaten_lesen(pfad, index_eintrag=None)
    assert daten.syntax == "UBL" and daten.nummer == "UBL-2026-042" and daten.warnungen == []
    assert (meta.korrespondent, meta.buchungsdatum, meta.betrag_netto, meta.betrag_brutto, meta.iban, meta.mwst_satz) == (
        "Muster Werkstatt GmbH", "2026-11-30", "140.00", "166.60", "DE02120300000000202051", "19")
    assert erechnung.daten_der_datei(_datei(tmp_path, "b.xml", b"<Brief/>")) is None
    assert erechnung.metadaten_lesen(tmp_path / "b.xml", index_eintrag=None) == (None, None)


def test_lauf_nimmt_xml_nicht_von_sich_aus_auf(tmp_path):
    ablage = tmp_path / "Ablage"
    ablage.mkdir()
    _datei(ablage, "Rechnung.xml", ubl_xml())
    _datei(ablage, "einstellungen.xml", b"<config>Sonderwort</config>")
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(ablage)])
    assert Indexer(konfig, synchron=True).lauf() == 0
    idx = Suchindex(konfig)
    assert idx.dokument_nach_pfad(str(ablage / "Rechnung.xml")) is None
    assert idx.datei_aufnehmen(str(ablage / "einstellungen.xml")) is None


def test_einsortierte_xrechnung_ist_suchbar(tmp_path):
    from src.utils.database import Database

    scan = tmp_path / "Scan"
    scan.mkdir()
    ablage = tmp_path / "Ablage"
    ablage.mkdir()
    quelle = _datei(scan, "rechnung.xml", ubl_xml())
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(ablage)])
    idx = Suchindex(konfig)
    datenbank = Database(db_path=str(tmp_path / "pdfsm.db"), suchindex=idx)
    ziel = ablage / "2026-11-30_Rechnung_Muster Werkstatt.xml"
    quelle.rename(ziel)
    assert datenbank.update_pdf_path(str(quelle), str(ziel), new_filename=ziel.name)
    d = idx.dokument_nach_pfad(str(ziel))
    assert d["typ"] == "office" and d["format"] == "xml" and d["textstatus"] == "text"
    assert idx.suche("Bremsbeläge")["gesamt"] == 1 and idx.suche("UBL-2026-042")["gesamt"] == 1
    assert Indexer(konfig, synchron=True).lauf() == 0  # der naechste Lauf laesst den Eintrag stehen
    assert idx.suche("Bremsbeläge")["gesamt"] == 1


# --------------------------------------------------------------------------- Dienst, Auslieferung

@braucht_saxon
def test_dienst_schreibt_ansicht(tmp_path, capsys, deutsch):
    from src.search import dienst

    quelle = _datei(tmp_path, "r.xml", ubl_xml())
    assert dienst.main(["xrechnung", str(quelle), "--ziel", str(tmp_path / "a.pdf")]) == 0
    assert "UBL-2026-042" in _text(tmp_path / "a.pdf") and "a.pdf" in capsys.readouterr().out


def test_dienst_lehnt_andere_dateien_ab(tmp_path, capsys):
    from src.search import dienst

    assert dienst.main(["xrechnung", str(_datei(tmp_path, "b.xml", b"<Brief/>"))]) == 1
    assert "keine XRechnung" in capsys.readouterr().err and not list(tmp_path.glob("*.pdf"))


def test_kosit_dateien_und_lizenz_werden_mitgeliefert():
    wurzel = Path(__file__).resolve().parents[1]
    for name in ("ubl-invoice-xr.xsl", "ubl-creditnote-xr.xsl", "cii-xr.xsl", "common-xr.xsl", "functions.xsl",
                 "xrechnung-html.xsl", "l10n/de.xml", "l10n/en.xml", "LICENSE", "LIESMICH.md",
                 "xrechnung-viewer.css", "xrechnung-viewer.js", "FileSaver-v2.0.5.js"):
        assert (xa.KOSIT_ORDNER / name).is_file(), name
    assert "Apache License" in (xa.KOSIT_ORDNER / "LICENSE").read_text(encoding="utf-8")
    # die Platzhalter enthalten kein Skript
    assert all(len((xa.KOSIT_ORDNER / n).read_text(encoding="utf-8").splitlines()) == 1
               for n in ("xrechnung-viewer.js", "FileSaver-v2.0.5.js"))
    spec = (wurzel / "pdf_sortier_meister.spec").read_text(encoding="utf-8")
    assert '"src/core/kosit_visualisierung"' in spec and "saxonche" in spec
    assert "saxonche" in (wurzel / "requirements.txt").read_text(encoding="utf-8")
    assert "kosit_visualisierung/l10n/*" in (wurzel / "pyproject.toml").read_text(encoding="utf-8")
