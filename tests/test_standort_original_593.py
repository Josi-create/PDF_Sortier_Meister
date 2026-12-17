"""Standort des Papier-Originals (Issue #593): Feld „Original“ im Detail-Panel, gespeichert in der PDF
und im Suchindex, im Reiter „Suche“ als Filter und in der Trefferzeile, beim Ablegen mehrerer PDFs fuer
alle auf einmal zu setzen; der zuletzt benutzte Standort wird vorgeschlagen.

Alle Dokumente, Namen und Standorte sind erfunden.
"""
from __future__ import annotations

import pytest

from src.core import standort_original
from src.core.pdf_metadata import PDFMetadata, read_metadata, write_metadata
from src.gui import stapel_rueckfrage
from src.search import db
from src.search.indexer import Indexer
from src.search.meldungen import meldungen
from tests import helfer_suche as h
from tests.test_notiz_298_gui import hauptfenster  # noqa: F401 - Fixture
from tests.test_stapel_ablage_218_gui import _markieren, stapel  # noqa: F401 - Fixture
from tests.test_auto_next_after_move_gui import fresh_singletons, main_window  # noqa: F401 - Fixtures


# --------------------------------------------------------------------------- PDF

def test_standort_wird_in_der_pdf_gespeichert_bleibt_und_laesst_sich_entfernen(tmp_path):
    pdf = h.pdf_mit_text(tmp_path / "Urkunde Übungsstraße.pdf", ["Urkunde"])
    assert write_metadata(pdf, PDFMetadata(korrespondent="Standesamt Musterstadt",
                                           standort="Ordner 7,\n Keller  Regal 2"))
    assert read_metadata(pdf).standort == "Ordner 7, Keller Regal 2"

    # ein anderer Schreibweg ohne das Feld laesst den Standort stehen
    assert write_metadata(pdf, PDFMetadata(steuerjahr="2026"))
    assert read_metadata(pdf).standort == "Ordner 7, Keller Regal 2"

    # "" entfernt ihn, die uebrigen Felder bleiben
    assert write_metadata(pdf, PDFMetadata(standort=""))
    gelesen = read_metadata(pdf)
    assert gelesen.standort is None
    assert gelesen.korrespondent == "Standesamt Musterstadt" and gelesen.steuerjahr == "2026"


def test_zuletzt_benutzte_standorte_neuester_zuerst(tmp_path):
    from src.utils.config import Config

    c = Config(config_path=tmp_path / "config-standort.json")
    assert standort_original.zuletzt(c) == ""
    standort_original.merken(c, "Ordner 7, Keller")
    standort_original.merken(c, "  Schrank  Büro ")
    standort_original.merken(c, "ordner 7, keller")  # gleiche Schreibweise ohne Gross/klein zaehlt einmal
    standort_original.merken(c, "   ")
    assert standort_original.liste(c) == ["ordner 7, keller", "Schrank Büro"]
    assert standort_original.zuletzt(c) == "ordner 7, keller"


# --------------------------------------------------------------------------- Suchindex

@pytest.fixture
def index_konfig(tmp_path):
    ablage = tmp_path / "Ablage Büro"
    ablage.mkdir()
    for name, standort in (("vertrag.pdf", "Ordner 7, Keller"), ("urkunde.pdf", "Schrank Büro"),
                           ("police.pdf", "Ordner 7, Keller")):
        pdf = h.pdf_mit_text(ablage / name, ["Unterlagen " + name])
        assert write_metadata(pdf, PDFMetadata(korrespondent="Muster GmbH", standort=standort))
    h.pdf_mit_text(ablage / "ohne.pdf", ["Unterlagen ohne Original"])
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(ablage)], prioritaet=[str(ablage)])
    assert Indexer(konfig, synchron=True).lauf() == 0
    return konfig


def test_indexlauf_liest_den_standort_und_der_filter_findet_ihn(index_konfig):
    con = db.verbinde(index_konfig.db_datei, nur_lesen=True)
    try:
        assert db.werte(con, "standort") == ["Ordner 7, Keller", "Schrank Büro"]
        erg = db.suche(con, "", standort="Ordner 7, Keller")
        assert sorted(t["name"] for t in erg["treffer"]) == ["police.pdf", "vertrag.pdf"]
        assert erg["treffer"][0]["standort"] == "Ordner 7, Keller"
        assert db.suche(con, "Unterlagen", standort="Schrank Büro")["gesamt"] == 1
        assert db.suche(con, "Unterlagen")["gesamt"] == 4
        assert db.suche(con, "", standort="Dachboden")["gesamt"] == 0
    finally:
        con.close()


def test_bestehender_index_bekommt_die_spalte_ohne_neuaufbau(tmp_path):
    pfad = tmp_path / "suche.db"
    dok_id = h.v1_datenbank(pfad)
    con = db.verbinde(pfad)
    try:
        db.ergaenze_schema(con)
        con.execute("ALTER TABLE dokumente DROP COLUMN standort")
        con.commit()
        # Index noch ohne die Spalte: der Filter findet nichts, kein Fehler
        assert db.suche(con, "", standort="Ordner 7")["gesamt"] == 0
        assert db.ergaenze_schema(con) is True
        assert db.metadaten_setzen(con, dok_id, {"standort": "Ordner 7"})
        assert db.suche(con, "", standort="Ordner 7")["gesamt"] == 1
        # ein allein geleerter Standort verschwindet
        assert db.metadaten_setzen(con, dok_id, {"standort": ""})
        assert db.dokument(con, dok_id)["standort"] is None
    finally:
        con.close()


# --------------------------------------------------------------------------- Reiter „Suche“

@pytest.fixture
def view(qtbot, tmp_path, index_konfig):
    from src.gui.search_view import SearchView
    from src.utils.config import Config

    c = Config(config_path=tmp_path / "config-suche.json")
    c.set_search_config(index_konfig)
    v = SearchView(c)
    qtbot.addWidget(v)
    yield v
    v.shutdown()


def test_suche_filter_original(qtbot, view):
    combo = view.meta_combos["standort"]
    view._werte_fuellen({})
    assert combo.isHidden() and view.standort_label.isHidden()  # ohne Standorte kein Filter
    view.refresh_status()
    qtbot.waitUntil(lambda: combo.count() == 3, timeout=10000)
    assert not combo.isHidden() and not view.standort_label.isHidden()
    assert "standort" not in view._filter_argumente()
    combo.setCurrentIndex(combo.findData("Schrank Büro"))
    assert view._filter_argumente()["standort"] == "Schrank Büro" and view._hat_filter()
    view._suche_starten()
    qtbot.waitUntil(lambda: len(view.karten()) == 1, timeout=10000)
    assert view.karten()[0].dok["name"] == "urkunde.pdf"

    # gespeicherte Suche merkt sich den Filter; "Suche leeren" setzt ihn zurueck
    zustand = view.suchzustand()
    assert zustand["standort"] == "Schrank Büro"
    view.leeren()
    assert combo.currentIndex() == 0
    view.suchzustand_setzen(zustand)
    assert combo.currentData() == "Schrank Büro"
    # eine Suche von aussen (Werkzeugleiste) laesst keinen alten Standort-Filter stehen
    view.suchen("Unterlagen")
    assert combo.currentIndex() == 0


def test_trefferzeile_nennt_den_standort():
    from src.gui.search_view import metadaten_zeile

    assert (metadaten_zeile({"korrespondent": "Muster GmbH", "standort": "Ordner 7, Keller"})
            == "Muster GmbH · Original: Ordner 7, Keller")
    assert metadaten_zeile({"korrespondent": "Muster GmbH", "standort": None}) == "Muster GmbH"


# --------------------------------------------------------------------------- Detail-Panel

def test_metadaten_speichern_schreibt_und_entfernt_den_standort(qtbot, hauptfenster, tmp_path, monkeypatch):
    win = hauptfenster
    monkeypatch.setattr(type(win.detail_panel), "_start_metadata_reader", lambda self, pfad: None)
    monkeypatch.setattr(type(win.detail_panel), "_vorschau_laden", lambda self, pfad: None)

    pdf = tmp_path / "Ablage" / "vertrag.pdf"
    win.detail_panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Vertrag", keywords=["vertrag"])
    win.selected_pdf_keywords = ["vertrag"]
    feld = win.detail_panel._metadata_inputs["standort"]
    feld.setText("Ordner 7, Keller")
    win._on_save_metadata_in_place()
    assert read_metadata(pdf).standort == "Ordner 7, Keller"
    assert meldungen.warten(10.0)
    assert win.db.suchindex.dokument_nach_pfad(str(pdf))["standort"] == "Ordner 7, Keller"
    # gemerkt: steht in der Vorschlagsliste des Felds
    assert standort_original.zuletzt(win.config) == "Ordner 7, Keller"
    assert win.detail_panel._standort_completer.model().stringList() == ["Ordner 7, Keller"]

    # beim naechsten Laden steht er wieder im Feld
    win.detail_panel.load_metadata_from_pdf(pdf)
    assert feld.text() == "Ordner 7, Keller"

    # Feld leeren und speichern: Standort weg, in der PDF und im Index
    feld.setText("")
    assert win.detail_panel.mit_frist_leerung(win.detail_panel.get_metadata())["standort"] == ""
    win._on_save_metadata_in_place()
    assert read_metadata(pdf).standort is None
    assert meldungen.warten(10.0)
    assert not win.db.suchindex.dokument_nach_pfad(str(pdf))["standort"]


# --------------------------------------------------------------------------- Ablegen mehrerer PDFs

def test_dialog_standort_fuer_alle(qtbot):
    standort = {"vorschlag": "Ordner 7, Keller", "liste": ["Ordner 7, Keller", "Schrank Büro"]}
    dialog = stapel_rueckfrage.StapelDialog("Titel", "Text", [("a.pdf", "b.pdf")], "Ja", "Nur",
                                            standort=standort)
    qtbot.addWidget(dialog)
    # vorgeschlagen, aber nicht gesetzt, solange der Haken fehlt
    assert dialog.standort_edit.text() == "Ordner 7, Keller" and not dialog.standort_check.isChecked()
    dialog._waehle(stapel_rueckfrage.UMBENENNEN)
    assert standort["wert"] is None

    dialog = stapel_rueckfrage.StapelDialog("Titel", "Text", [("a.pdf", None)], "Ja", "Nur",
                                            standort=standort)
    qtbot.addWidget(dialog)
    dialog.standort_edit.clear()
    dialog.standort_edit.textEdited.emit("Schrank  Büro ")  # Tippen setzt den Haken
    dialog.standort_edit.setText("Schrank  Büro ")
    assert dialog.standort_check.isChecked()
    dialog._waehle(stapel_rueckfrage.NUR_VERSCHIEBEN)
    assert standort["wert"] == "Schrank Büro"

    # ohne ``standort`` wie bisher
    dialog = stapel_rueckfrage.StapelDialog("Titel", "Text", [("a.pdf", None)], "Ja", "Nur")
    qtbot.addWidget(dialog)
    assert dialog.standort_check is None


def _frage_mit_standort(monkeypatch, wahl, wert):
    angeboten = []

    def frage(parent, titel, text, zeilen, ja_text, nur_text, standort=None):
        angeboten.append(dict(standort) if standort is not None else None)
        if standort is not None:
            standort["wert"] = wert
        return wahl

    monkeypatch.setattr(stapel_rueckfrage, "frage", frage)
    return angeboten


def test_verschieben_mehrerer_setzt_den_standort_fuer_alle(stapel, monkeypatch):
    win, a, b, ziel = stapel["win"], stapel["a"], stapel["b"], stapel["ziel"]
    standort_original.merken(win.config, "Schrank Büro")
    angeboten = _frage_mit_standort(monkeypatch, stapel_rueckfrage.UMBENENNEN, "Ordner 7, Keller")
    _markieren(win, a, b)

    win.on_suggestion_clicked(ziel)

    # der zuletzt benutzte Standort wird vorgeschlagen
    assert angeboten == [{"vorschlag": "Schrank Büro", "liste": ["Schrank Büro"], "ohne": 0}]
    assert len(stapel["geschrieben"]) == 2
    assert all(m["standort"] == "Ordner 7, Keller" for _p, m in stapel["geschrieben"])
    # und der neue beim naechsten Mal
    assert standort_original.liste(win.config) == ["Ordner 7, Keller", "Schrank Büro"]


def test_nur_verschieben_notiert_nur_den_standort(stapel, monkeypatch):
    win, a, b, ziel = stapel["win"], stapel["a"], stapel["b"], stapel["ziel"]
    _frage_mit_standort(monkeypatch, stapel_rueckfrage.NUR_VERSCHIEBEN, "Schrank Büro")
    notiert = []
    monkeypatch.setattr(win, "_standort_schreiben_async", lambda p, s: notiert.append((p.name, s)))
    _markieren(win, a, b)

    win.on_suggestion_clicked(ziel)

    assert sorted(notiert) == [("a.pdf", "Schrank Büro"), ("b.pdf", "Schrank Büro")]
    assert stapel["geschrieben"] == []  # sonst nichts am Dokument notiert


def test_standort_schreiben_notiert_nur_den_standort(stapel, tmp_path):
    win = stapel["win"]
    (tmp_path / "Ablage Büro").mkdir()
    a = h.pdf_mit_text(tmp_path / "Ablage Büro" / "vertrag.pdf", ["Vertrag"])
    assert write_metadata(a, PDFMetadata(korrespondent="Muster GmbH"))
    win._standort_schreiben_async(a, "Ordner 7, Keller")
    win._wait_for_metadata_writes([a])
    gelesen = read_metadata(a)
    assert gelesen.standort == "Ordner 7, Keller" and gelesen.korrespondent == "Muster GmbH"


def test_ohne_standort_bleibt_der_aufruf_wie_bisher(stapel):
    """Eine einzelne Datei: kein Feld "Standort für alle" (dafuer gibt es das Feld im Detail-Panel)."""
    win, a, ziel = stapel["win"], stapel["a"], stapel["ziel"]
    win.stapel_verschieben([a], ziel)
    assert any(ziel.iterdir())
    assert all("standort" not in m for _p, m in stapel["geschrieben"])
