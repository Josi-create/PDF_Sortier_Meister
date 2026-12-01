"""Felder direkt im Suchtext (Issue #442): ``Heizkosten steuerjahr:2025 kategorie:Nebenkosten``.

Der Uebersetzer (``src/search/suchfelder.py``), die Suche im Index und die Wege
dorthin: Chat (Werkzeug ``suche`` und Suche vorab), MCP-Werkzeug ``suche``.
Erfundene Dokumente unter ``tmp_path``, kein Netz.
"""
from __future__ import annotations

from datetime import datetime

import pytest

from src.ml.llm_provider import WerkzeugAufruf
from src.rag.retrieval import RetrievalService
from src.rag.werkzeuge import Werkzeugkasten
from src.search import db, mcp_server, suchfelder
from src.utils.config import ChatConfig
from src.utils.database import Database
from tests import helfer_suche as h


# --------------------------------------------------------------------------- Uebersetzer

def test_felder_werden_aus_dem_text_genommen():
    z = suchfelder.zerlege("Heizkosten steuerjahr:2025 kategorie:Nebenkosten")
    assert z.rest == "Heizkosten"
    assert z.felder == {"steuerjahr": "2025", "kategorie": "Nebenkosten"}
    assert z.stuecke == ["steuerjahr:2025", "kategorie:Nebenkosten"]


def test_zwei_woerter_in_anfuehrungszeichen_und_englische_namen():
    z = suchfelder.zerlege('Abschlag Correspondent:"Stadtwerke Musterstadt" TAXYEAR:2024 tag:Steuer/Haus type:pdf')
    assert z.rest == "Abschlag"
    assert z.felder == {"korrespondent": "Stadtwerke Musterstadt", "steuerjahr": "2024",
                        "schlagwort": "Steuer/Haus", "typ": "pdf"}


@pytest.mark.parametrize("text, von, bis", [
    ("jahr:2024", "2024-01-01", "2024-12-31"),
    ("year:2023", "2023-01-01", "2023-12-31"),
    ("datum:2024-02", "2024-02-01", "2024-02-29"),
    ("date:2024-03-15", "2024-03-15", "2024-03-15"),
    ("datum:03.2025", "2025-03-01", "2025-03-31"),
    ("datum:5.3.2025", "2025-03-05", "2025-03-05"),
])
def test_zeitraum(text, von, bis):
    z = suchfelder.zerlege("Rechnung " + text)
    assert z.rest == "Rechnung" and z.felder == {"von": von, "bis": bis}


def test_typ_mit_aliasen_und_mehreren_werten():
    assert suchfelder.zerlege("typ:Excel,pdf").felder == {"typ": "office,pdf"}
    assert suchfelder.zerlege("typ:email").felder == {"typ": "mail"}


@pytest.mark.parametrize("text", [
    "betreff:Mahnung",            # unbekanntes Feld
    "jahr:abc", "datum:2024-13", "datum:31.02.2024", "steuerjahr:24", "typ:video",   # unbrauchbarer Wert
    "kategorie:", "Kategorie: Rechnung",                                              # kein Wert am Feld
    '"siehe steuerjahr:2025 unten"',                                                  # in einer Wortfolge
    "https://example.org/typ:pdf", "Dateityp:pdf",                                    # mitten im Wort
])
def test_alles_andere_bleibt_suchtext(text):
    z = suchfelder.zerlege(text)
    assert z.rest == text and z.felder == {} and z.stuecke == []


def test_letztes_feld_gilt_und_operatoren_am_rand_verschwinden():
    assert suchfelder.zerlege("steuerjahr:2023 ODER steuerjahr:2024") == ("", {"steuerjahr": "2024"},
                                                                          ["steuerjahr:2023", "steuerjahr:2024"])
    assert suchfelder.zerlege("Heizkosten UND kategorie:Nebenkosten").rest == "Heizkosten"
    assert suchfelder.zerlege("typ:pdf Rechnung NICHT Mahnung").rest == "Rechnung NICHT Mahnung"


def test_nur_bestimmte_felder_herausnehmen():
    z = suchfelder.zerlege("Strom steuerjahr:2024 typ:pdf", nur={"steuerjahr"})
    assert z.rest == "Strom typ:pdf" and z.felder == {"steuerjahr": "2024"}


def test_schreibweisen():
    bekannte = ["Rechnung", "Nebenkosten", "Heizkosten", ""]
    assert suchfelder.schreibweisen("rechnung", bekannte) == ["Rechnung"]
    assert suchfelder.schreibweisen("kosten", bekannte) == ["Nebenkosten", "Heizkosten"]
    assert suchfelder.schreibweisen("Vertrag", bekannte) == ["Vertrag"]


# --------------------------------------------------------------------------- Suche im Index

def _zeit(jahr: int, monat: int, tag: int) -> float:
    return datetime(jahr, monat, tag, 12).timestamp()


def _dok(pfad, typ="pdf", fmt="pdf", datum=0.0):
    return {"pfad": pfad, "datei": pfad, "name": pfad.rsplit("/", 1)[-1], "ordner": "/ablage",
            "typ": typ, "format": fmt, "groesse": 1, "mtime_ns": 1, "datum": datum, "seiten": 1,
            "textstatus": "text"}


@pytest.fixture
def con(tmp_path):
    c = db.verbinde(tmp_path / "Größe" / "suche.db")
    db.init(c)
    dokumente = [
        ("/ablage/Heizkosten 2025.pdf", "pdf", _zeit(2026, 2, 10), "Heizkosten Abrechnung Musterweg 1",
         {"steuerjahr": "2025", "kategorie": "Nebenkosten", "korrespondent": "Stadtwerke Musterstadt",
          "schlagwoerter": "Steuer/Haus, Wohnung"}),
        ("/ablage/Heizkosten 2024.pdf", "pdf", _zeit(2025, 3, 15), "Heizkosten Abrechnung Vorjahr",
         {"steuerjahr": "2024", "kategorie": "Nebenkosten", "korrespondent": "Stadtwerke Beispielstadt"}),
        ("/ablage/Heizkosten Angebot.pdf", "pdf", _zeit(2025, 3, 20), "Heizkosten sparen Angebot",
         {"steuerjahr": "2025", "kategorie": "Werbung", "korrespondent": "Max Mustermann GmbH"}),
        ("/ablage/Heizkosten Notiz.md", "md", _zeit(2024, 6, 1), "Heizkosten Notiz ohne Metadaten", {}),
    ]
    for pfad, typ, datum, text, meta in dokumente:
        dok_id = db.speichere(c, _dok(pfad, typ, typ, datum), [(1, "text", text)])
        if meta:
            db.metadaten_setzen(c, dok_id, meta)
    c.commit()
    yield c
    c.close()


def _namen(con, abfrage, **kw):
    return sorted(t["name"] for t in db.suche(con, abfrage, **kw)["treffer"])


def test_issue_beispiel(con):
    assert _namen(con, "Heizkosten") == ["Heizkosten 2024.pdf", "Heizkosten 2025.pdf", "Heizkosten Angebot.pdf",
                                         "Heizkosten Notiz.md"]
    assert _namen(con, "Heizkosten steuerjahr:2025 kategorie:Nebenkosten") == ["Heizkosten 2025.pdf"]
    assert _namen(con, "Heizkosten steuerjahr:2025") == ["Heizkosten 2025.pdf", "Heizkosten Angebot.pdf"]


def test_nur_felder_ohne_suchwort_liefern_alle_passenden(con):
    erg = db.suche(con, "kategorie:Nebenkosten")
    assert sorted(t["name"] for t in erg["treffer"]) == ["Heizkosten 2024.pdf", "Heizkosten 2025.pdf"]
    assert erg["gesamt"] == 2


def test_schreibweise_von_kategorie_und_korrespondent_ist_egal(con):
    assert _namen(con, "heizkosten KATEGORIE:nebenkosten") == ["Heizkosten 2024.pdf", "Heizkosten 2025.pdf"]
    assert _namen(con, 'korrespondent:"stadtwerke musterstadt"') == ["Heizkosten 2025.pdf"]
    # Teil des Namens: alle Absender, die ihn enthalten
    assert _namen(con, "korrespondent:stadtwerke") == ["Heizkosten 2024.pdf", "Heizkosten 2025.pdf"]
    assert _namen(con, "Heizkosten korrespondent:Unbekannt") == []


def test_schlagwort_typ_und_zeitraum(con):
    assert _namen(con, "schlagwort:steuer") == ["Heizkosten 2025.pdf"]       # Oberebene, Schreibweise egal
    assert _namen(con, "tag:Steuer/Haus") == ["Heizkosten 2025.pdf"]
    assert _namen(con, "Heizkosten typ:md") == ["Heizkosten Notiz.md"]
    assert _namen(con, "Heizkosten jahr:2025") == ["Heizkosten 2024.pdf", "Heizkosten Angebot.pdf"]
    assert _namen(con, "Heizkosten datum:2025-03-15") == ["Heizkosten 2024.pdf"]
    assert _namen(con, "Heizkosten datum:2026-02") == ["Heizkosten 2025.pdf"]


def test_feld_im_text_geht_dem_filter_vor_andere_filter_bleiben(con):
    assert _namen(con, "Heizkosten steuerjahr:2024", steuerjahr="2025") == ["Heizkosten 2024.pdf"]
    assert _namen(con, "Heizkosten steuerjahr:2025", kategorie="Werbung") == ["Heizkosten Angebot.pdf"]


def test_unbekanntes_feld_ist_suchtext_und_kein_fehler(con):
    assert _namen(con, "betreff:Heizkosten") == []
    assert _namen(con, "Heizkosten jahr:abc") == []
    # Feld in einer Wortfolge: wird als Text gesucht
    assert _namen(con, '"Abrechnung Vorjahr" steuerjahr:2024') == ["Heizkosten 2024.pdf"]


def test_fundstellen_hervorheben_ohne_die_felder(con):
    dok_id = db.suche(con, "Heizkosten steuerjahr:2024")["treffer"][0]["id"]
    seiten = db.seiten_text(con, dok_id, hervorheben="Heizkosten steuerjahr:2024")
    assert "\x02Heizkosten\x03" in seiten[0]["text"]


# --------------------------------------------------------------------------- Chat und MCP

@pytest.fixture
def daten(tmp_path):
    daten = Database(tmp_path / "t.db")
    ablage = tmp_path / "Ablage Größe"
    ablage.mkdir()
    for name, text, meta in [
        ("Abschlag_2024.pdf", "Stromrechnung Abschlag Jahresverbrauch Musterweg 1",
         {"steuerjahr": "2024", "kategorie": "Rechnung", "korrespondent": "Stadtwerke Musterstadt"}),
        ("Abschlag_2025.pdf", "Stromrechnung Abschlag neuer Tarif Musterweg 1",
         {"steuerjahr": "2025", "kategorie": "Rechnung", "korrespondent": "Stadtwerke Musterstadt"}),
        ("Scan_0001.pdf", "Stromrechnung Abschlag ohne Angaben", {}),
    ]:
        h.pdf_mit_text(ablage / name, [text])
        daten.index_document(str(ablage / name), name, **meta)
    return daten


def test_chat_werkzeug_suche_versteht_felder(daten):
    kasten = Werkzeugkasten(daten, ChatConfig())
    text = kasten.ausfuehren(WerkzeugAufruf("suche", {"abfrage": "Stromrechnung steuerjahr:2025"}))
    assert text.startswith("1 Treffer für „Stromrechnung steuerjahr:2025“:")
    assert "Abschlag_2025.pdf" in text and "Abschlag_2024.pdf" not in text

    nur_felder = kasten.ausfuehren(WerkzeugAufruf("suche", {"abfrage": "korrespondent:stadtwerke steuerjahr:2024"}))
    assert "Abschlag_2024.pdf" in nur_felder and "Abschlag_2025.pdf" not in nur_felder
    assert "steuerjahr:2024" in next(w.beschreibung for w in kasten.definitionen() if w.name == "suche")


def test_chat_suche_vorab_nimmt_felder_als_harte_filter(daten):
    namen = [d.filename for d in RetrievalService(daten).retrieve("Was kostet der Abschlag? steuerjahr:2025")]
    assert namen == ["Abschlag_2025.pdf"]


def test_mcp_werkzeug_suche_versteht_felder(daten):
    text = mcp_server.werkzeug_suche(daten.suchindex, "Stromrechnung kategorie:rechnung jahr:1999")
    assert "Abschlag_" not in text
    text = mcp_server.werkzeug_suche(daten.suchindex, "Stromrechnung taxyear:2024")
    assert "Abschlag_2024.pdf" in text and "Abschlag_2025.pdf" not in text and "Scan_0001.pdf" not in text
