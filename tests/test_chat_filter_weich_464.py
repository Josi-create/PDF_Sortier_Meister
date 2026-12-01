"""Chat: Filter fuer Jahr und Betrag sind weich wie der Absender (Issue #464, Folge von #264).

1. Suche vorab: Steht "2024" oder "49,99 Euro" in der Frage, bleiben Dokumente
   ohne gespeichertes Steuerjahr bzw. ohne Betrag nicht mehr aussen vor. Bleibt
   das Ergebnis duenn, fuellt dieselbe Suche ohne diese Filter auf; Treffer mit
   passendem Filter stehen vorn.
2. Werkzeug ``suche``: Ergibt der Filter ``steuerjahr`` (Argument oder Feld im
   Suchtext, #442) nichts, kommen gleich die Treffer ohne ihn, mit Vermerk.

Echte ``Database`` mit Suchindex unter ``tmp_path``, erfundene PDFs, kein Netz.
"""
from __future__ import annotations

import pytest

from src.ml.llm_provider import WerkzeugAufruf
from src.rag.retrieval import RetrievalService
from src.rag.werkzeuge import Werkzeugkasten
from src.utils.config import ChatConfig
from src.utils.database import Database
from tests import helfer_suche as h

MIT_JAHR = "Stadtwerke_Stromrechnung.pdf"
OHNE_ANGABEN = "Scan_0001.pdf"
FALSCHES_JAHR = "Scan_0002.pdf"
FREMD = "Scan_0003.pdf"


@pytest.fixture
def db(tmp_path):
    """Stromrechnungen mit Steuerjahr und Betrag, ohne beides und mit falsch erkanntem Jahr; ein fremdes Dokument."""
    db = Database(tmp_path / "t.db")
    ablage = tmp_path / "Ablage Größe"  # Pfad mit Umlaut und Leerzeichen
    ablage.mkdir()
    dateien = [
        (MIT_JAHR, "Stromrechnung Jahresabrechnung Abschlag Musterweg 1",
         {"steuerjahr": "2024", "betrag": "49.99", "korrespondent": "Stadtwerke Musterstadt"}),
        (OHNE_ANGABEN, "Stromrechnung 2024 Nachzahlung 49,99 Euro Musterweg 1", {}),
        (FALSCHES_JAHR, "Stromrechnung 2024 Zählerstand Musterweg 1", {"steuerjahr": "2023", "betrag": "12.00"}),
        (FREMD, "Kraftfahrtversicherung Beitragsrechnung Jahresbeitrag", {"steuerjahr": "2024", "betrag": "480.00"}),
    ]
    for name, text, meta in dateien:
        h.pdf_mit_text(ablage / name, [text])
        db.index_document(str(ablage / name), name, **meta)
    return db


# --------------------------------------------------------------------------- 1) Suche vorab

def test_jahr_in_der_frage_wirft_dokumente_ohne_steuerjahr_nicht_mehr_heraus(db):
    rs = RetrievalService(db)
    frage = "Wie hoch war die Stromrechnung 2024?"
    assert rs._extract_filters(frage) == {"steuerjahr": "2024"}

    namen = [d.filename for d in rs.retrieve(frage, k=8)]

    # Treffer mit dem Steuerjahr zuerst, dahinter die ohne Angabe und die mit falsch erkanntem Jahr
    assert namen[0] == MIT_JAHR
    assert OHNE_ANGABEN in namen and FALSCHES_JAHR in namen
    assert len(namen) == len(set(namen))


def test_betrag_in_der_frage_wirft_dokumente_ohne_betrag_nicht_mehr_heraus(db):
    rs = RetrievalService(db)
    frage = "Wofür war die Stromrechnung über 49,99 Euro?"
    assert set(rs._extract_filters(frage)) == {"betrag_von", "betrag_bis"}

    namen = [d.filename for d in rs.retrieve(frage, k=8)]

    assert namen[0] == MIT_JAHR
    assert OHNE_ANGABEN in namen


def test_nur_dokumente_ohne_angabe_werden_gefunden(db):
    # Kein Dokument mit "Nachzahlung" oder "2024" im Text hat das Steuerjahr 2024: frueher null Treffer
    namen = [d.filename for d in RetrievalService(db).retrieve("Welche Nachzahlung gab es 2024?")]
    assert namen[0] == OHNE_ANGABEN and set(namen) == {OHNE_ANGABEN, FALSCHES_JAHR}


def test_genug_treffer_mit_filter_bleiben_unter_sich(db, monkeypatch):
    rs = RetrievalService(db)
    aufrufe = []
    echt = rs._suche
    monkeypatch.setattr(rs, "_suche", lambda *a, **kw: aufrufe.append(kw) or echt(*a, **kw))

    namen = [d.filename for d in rs.retrieve("Wie hoch war die Stromrechnung 2024?", k=1)]

    assert namen == [MIT_JAHR]
    assert len(aufrufe) == 1 and aufrufe[0].get("steuerjahr") == "2024"


def test_absender_faellt_zuerst_weg_dann_jahr_und_betrag(db, monkeypatch):
    rs = RetrievalService(db)
    assert rs._weichere_filter({}) == []
    assert rs._weichere_filter({"korrespondent": "Stadtwerke"}) == [{}]
    assert rs._weichere_filter({"steuerjahr": "2024", "betrag_von": 1.0, "betrag_bis": 2.0}) == [{}]
    assert rs._weichere_filter({"korrespondent": "Stadtwerke", "steuerjahr": "2024"}) == [{"steuerjahr": "2024"}, {}]

    filter_je_suche = []
    echt = rs._suche
    monkeypatch.setattr(rs, "_suche", lambda *a, **kw: filter_je_suche.append(
        {n: w for n, w in kw.items() if n != "limit"}) or echt(*a, **kw))
    namen = [d.filename for d in rs.retrieve("Stromrechnung Stadtwerke 2024", k=8)]

    assert filter_je_suche == [{"steuerjahr": "2024", "korrespondent": "Stadtwerke"}, {"steuerjahr": "2024"}, {}]
    # mit Steuerjahr (zweite Stufe) vor denen ohne (dritte Stufe)
    assert namen[0] == MIT_JAHR and set(namen[1:]) == {OHNE_ANGABEN, FALSCHES_JAHR}


def test_getipptes_feld_bleibt_hart(db):
    # steuerjahr:2024 im Text ist ausdruecklich gewollt (#442), nicht geraten
    namen = [d.filename for d in RetrievalService(db).retrieve("Wie hoch war die Stromrechnung? steuerjahr:2024", k=8)]
    assert namen == [MIT_JAHR]


# --------------------------------------------------------------------------- 2) Werkzeug suche

def _kasten(db) -> Werkzeugkasten:
    return Werkzeugkasten(db, ChatConfig())


def test_werkzeug_suche_ohne_treffer_mit_steuerjahr_sucht_ohne_es(db):
    kasten = _kasten(db)
    text = kasten.ausfuehren(WerkzeugAufruf("suche", {"abfrage": "Nachzahlung", "steuerjahr": "2024"}))

    assert text.startswith("Keine Treffer für „Nachzahlung“ (steuerjahr=2024): Kein Dokument mit diesen Wörtern "
                           "hat das gespeicherte Steuerjahr „2024“")
    assert "Dieselbe Suche ohne den Filter steuerjahr:" in text
    assert "1 Treffer für „Nachzahlung“:" in text and OHNE_ANGABEN in text
    assert kasten.protokoll[-1].zusammenfassung == (
        "Suche „Nachzahlung“ (steuerjahr=2024): keine Treffer - ohne Filter steuerjahr 1 Treffer (D1)"
    )
    assert [d.filename for d in kasten.dokumente()] == [OHNE_ANGABEN]


def test_werkzeug_suche_feld_im_suchtext_ist_genauso_weich(db):
    kasten = _kasten(db)
    text = kasten.ausfuehren(WerkzeugAufruf("suche", {"abfrage": "Nachzahlung steuerjahr:2024"}))

    assert text.startswith("Keine Treffer für „Nachzahlung steuerjahr:2024“: Kein Dokument")
    assert "1 Treffer für „Nachzahlung“:" in text and OHNE_ANGABEN in text
    assert kasten.protokoll[-1].zusammenfassung == (
        "Suche „Nachzahlung steuerjahr:2024“: keine Treffer - ohne Filter steuerjahr 1 Treffer (D1)"
    )


def test_werkzeug_suche_mit_treffern_zum_steuerjahr_bleibt_gefiltert(db):
    kasten = _kasten(db)
    text = kasten.ausfuehren(WerkzeugAufruf("suche", {"abfrage": "Stromrechnung", "steuerjahr": "2024"}))
    assert text.startswith("1 Treffer für „Stromrechnung“ (steuerjahr=2024):")
    assert OHNE_ANGABEN not in text and FALSCHES_JAHR not in text


def test_werkzeug_suche_absender_und_steuerjahr_fallen_zusammen_weg(db):
    kasten = _kasten(db)
    text = kasten.ausfuehren(WerkzeugAufruf(
        "suche", {"abfrage": "Nachzahlung", "steuerjahr": "2024", "korrespondent": "Stadtwerke Musterstadt"}))

    assert "Korrespondenten „Stadtwerke Musterstadt“ und das gespeicherte Steuerjahr „2024“" in text
    assert "Dieselbe Suche ohne die Filter korrespondent und steuerjahr:" in text
    assert OHNE_ANGABEN in text
    assert kasten.protokoll[-1].zusammenfassung.endswith(
        "keine Treffer - ohne Filter korrespondent und steuerjahr 1 Treffer (D1)")


def test_werkzeug_suche_nur_der_stoerende_filter_faellt_weg(db):
    kasten = _kasten(db)
    # Absender stimmt, Steuerjahr nicht: der Absender bleibt als Filter stehen
    text = kasten.ausfuehren(WerkzeugAufruf(
        "suche", {"abfrage": "Stromrechnung", "steuerjahr": "2022", "korrespondent": "Stadtwerke Musterstadt"}))
    assert "Dieselbe Suche ohne den Filter steuerjahr:" in text
    assert "1 Treffer für „Stromrechnung“ (korrespondent=Stadtwerke Musterstadt):" in text
    assert MIT_JAHR in text and OHNE_ANGABEN not in text


def test_werkzeug_suche_auch_ohne_filter_nichts(db):
    kasten = _kasten(db)
    text = kasten.ausfuehren(WerkzeugAufruf("suche", {"abfrage": "Segelboot", "steuerjahr": "2024"}))
    assert text.startswith("Keine Treffer für „Segelboot“ (steuerjahr=2024).")
    assert kasten.protokoll[-1].zusammenfassung == "Suche „Segelboot“ (steuerjahr=2024): keine Treffer"
    assert len(kasten.suchversuche()) == 1


def test_werkzeug_suche_nur_feld_ohne_suchwort_bleibt_ohne_treffer(db):
    # Ohne Suchwort gibt es nichts, womit ohne den Filter gesucht werden koennte
    text = _kasten(db).ausfuehren(WerkzeugAufruf("suche", {"abfrage": "steuerjahr:1999"}))
    assert text.startswith("Keine Treffer für „steuerjahr:1999“.")
