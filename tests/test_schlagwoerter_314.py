"""Schlagwoerter, Issue #314: fremde Stichwoerter bleiben aus den Listen, vorhandene Schreibweise gilt.

Alle Dokumente und Schlagwoerter sind erfunden.
"""
from __future__ import annotations

import pytest

from src.core import schlagwoerter as sw
from src.core.pdf_metadata import PDFMetadata, write_metadata
from src.search import db
from src.search.indexer import Indexer
from src.search.suchindex import Suchindex
from tests import helfer_suche as h


# --------------------------------------------------------------------------- Schreibweise

def test_angleichen_nimmt_die_vorhandene_schreibweise():
    bekannte = ["Haus", "Steuer", "Steuer/Werbungskosten", "Büro/Möbel"]
    assert sw.angleichen(["steuer/werbungskosten", "HAUS", "Garten"], bekannte) == [
        "Steuer/Werbungskosten", "Haus", "Garten"]
    # neue Unterebene: die Schreibweise der laengsten bekannten Oberebene gilt
    assert sw.angleichen(["steuer/werbungskosten/Fahrt", "STEUER/neu"], bekannte) == [
        "Steuer/Werbungskosten/Fahrt", "Steuer/neu"]
    # Umlaute
    assert sw.angleichen(["büro/möbel"], bekannte) == ["Büro/Möbel"]
    # zwei Eingaben, die auf dasselbe hinauslaufen, ergeben einen Eintrag
    assert sw.angleichen(["steuer", "Steuer"], bekannte) == ["Steuer"]
    # ohne bekannte Schlagwoerter und bei leerer Eingabe aendert sich nichts
    assert sw.angleichen(["steuer/x"], []) == ["steuer/x"]
    assert sw.angleichen([], bekannte) == [] and sw.angleichen(None, bekannte) == []


def test_angleichen_laesst_stehen_was_genau_so_bekannt_oder_schon_am_dokument_ist():
    # beide Schreibweisen gibt es schon: die getippte bleibt; sonst gilt die erste der Liste
    bekannte = ["Steuer/Werbungskosten", "Steuer/werbungskosten"]
    assert sw.angleichen(["Steuer/werbungskosten"], bekannte) == ["Steuer/werbungskosten"]
    assert sw.angleichen(["steuer/WERBUNGSKOSTEN"], bekannte) == ["Steuer/Werbungskosten"]
    # was das Dokument schon traegt, wird nicht umgeschrieben
    assert sw.angleichen("haus, steuer", ["Haus", "Steuer"], behalten="haus") == ["haus", "Steuer"]


# --------------------------------------------------------------------------- Listen

@pytest.fixture
def index(tmp_path):
    ablage = tmp_path / "Ablage"
    ablage.mkdir()
    daten = {
        # ein Handbuch aus fremder Quelle mit eigenen Stichwoertern
        "handbuch.pdf": PDFMetadata(schlagwoerter="Bedienungsanleitung, Modell X/Zubehör"),
        "stuhl.pdf": PDFMetadata(keywords="rechnung", schlagwoerter="Steuer/Werbungskosten"),
        "fahrt.pdf": PDFMetadata(schlagwoerter="Steuer/Werbungskosten"),
        "garten.pdf": PDFMetadata(schlagwoerter="Garten/Geräte"),
    }
    for name, meta in daten.items():
        assert write_metadata(h.pdf_mit_text(ablage / name, [f"Dokument {name}"]), meta)
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(ablage)])
    assert Indexer(konfig, synchron=True).lauf() == 0
    return Suchindex(konfig), ablage


def test_listen_zeigen_nur_mehrfach_benutzte_oder_im_programm_gespeicherte(index):
    idx, ablage = index
    assert idx.schlagwoerter() == ["Steuer", "Steuer/Werbungskosten"]
    assert idx.schlagwoerter(haeufigste=5) == ["Steuer", "Steuer/Werbungskosten"]

    # im Programm gespeichert: erscheint auch als einziges Dokument, samt Oberebene
    assert idx.metadaten_setzen(str(ablage / "garten.pdf"), {"schlagwoerter": "Garten/Geräte"})
    assert idx.schlagwoerter() == ["Garten", "Garten/Geräte", "Steuer", "Steuer/Werbungskosten"]

    # ein zweites Dokument mit demselben fremden Stichwort: jetzt zaehlt es
    assert write_metadata(h.pdf_mit_text(ablage / "handbuch2.pdf", ["Dokument"]),
                          PDFMetadata(schlagwoerter="Bedienungsanleitung"))
    assert Indexer(idx.konfig, synchron=True).lauf() == 0
    assert idx.schlagwoerter() == [
        "Bedienungsanleitung", "Garten", "Garten/Geräte", "Steuer", "Steuer/Werbungskosten"]


def test_filter_findet_auch_schlagwoerter_die_nicht_in_der_liste_stehen(index):
    idx, _ablage = index
    assert [t["name"] for t in idx.suche("", schlagwort="Bedienungsanleitung")["treffer"]] == ["handbuch.pdf"]
    # im Suchtext, Gross-/Kleinschreibung egal (Issue #442)
    assert [t["name"] for t in idx.suche("schlagwort:bedienungsanleitung")["treffer"]] == ["handbuch.pdf"]
    con = idx._lesen()
    try:
        alle = dict(db.schlagwoerter(con, alle=True))
    finally:
        con.close()
    assert alle["Bedienungsanleitung"] == 1 and alle["Modell X/Zubehör"] == 1 and alle["Steuer"] == 2


def test_ki_bekommt_keine_fremden_stichwoerter(index):
    idx, _ablage = index
    sw.quelle_setzen(idx.schlagwoerter)
    try:
        assert sw.benutzte(40) == ["Steuer", "Steuer/Werbungskosten"]
        assert sw.nur_bekannte("Bedienungsanleitung, steuer/werbungskosten", sw.benutzte()) == [
            "Steuer/Werbungskosten"]
    finally:
        sw.quelle_setzen(None)
