"""Ein Feld fuer viele Dokumente auf einmal setzen (Issue #602): Steuerjahr, Kategorie, Schlagwort
(hinzufuegen) und Standort des Originals - aus der Ordneransicht und dem Reiter „Suche“, mit
Rueckfrage, in PDF und Suchindex, mit Strg+Z rueckgaengig.

Alle Dokumente, Namen und Werte sind erfunden.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from PyQt6.QtCore import QPoint, Qt

from src.core import feld_fuer_alle as kern
from src.core.pdf_metadata import PDFMetadata, read_metadata, write_metadata
from src.search import db
from src.search.indexer import Indexer
from src.search.meldungen import meldungen
from tests import helfer_suche as h
from tests.test_notiz_298_gui import hauptfenster  # noqa: F401 - Fixture


def _pdf(pfad: Path, **meta) -> Path:
    h.pdf_mit_text(pfad, ["Rechnung Handwerker " + pfad.stem])
    if meta:
        assert write_metadata(pfad, PDFMetadata(**meta))
    return pfad


# --------------------------------------------------------------------------- Kern

def test_wert_saeubern():
    assert kern.wert_saeubern(kern.STEUERJAHR, " 2025 ") == "2025"
    assert kern.wert_saeubern(kern.STEUERJAHR, "25") == ""
    assert kern.wert_saeubern(kern.STEUERJAHR, "Jahr 2025") == ""
    assert kern.wert_saeubern(kern.KATEGORIE, "  Rechnung ") == "Rechnung"
    assert kern.wert_saeubern(kern.KATEGORIE, "Rechnung/Vertrag/Steuer") == ""  # abgeschriebene Auswahlliste
    assert kern.wert_saeubern(kern.SCHLAGWORT, "Haus ,  Steuer / Handwerker") == "Haus, Steuer/Handwerker"
    assert kern.wert_saeubern(kern.STANDORT, " Ordner 7,\n Keller ") == "Ordner 7, Keller"


@pytest.mark.parametrize("feld, wert, attr", [
    (kern.STEUERJAHR, "2025", "steuerjahr"),
    (kern.KATEGORIE, "Rechnung", "subject"),
    (kern.STANDORT, "Ordner 7, Keller", "standort"),
])
def test_setzen_und_zuruecksetzen_ohne_alten_wert(tmp_path, feld, wert, attr):
    pdf = _pdf(tmp_path / "Ölofen Übung.pdf", korrespondent="Max Mustermann")
    erg = kern.setzen(pdf, feld, wert)
    assert erg.status == "gesetzt" and erg.alt is None
    assert erg.index_felder == {kern.INDEX_FELD[feld]: wert}
    gelesen = read_metadata(pdf)
    assert getattr(gelesen, attr) == wert and gelesen.korrespondent == "Max Mustermann"

    # derselbe Wert noch einmal: nichts zu schreiben
    assert kern.setzen(pdf, feld, wert).status == "unveraendert"

    zurueck = kern.zuruecksetzen(pdf, feld, None)
    assert zurueck.status == "gesetzt"
    assert zurueck.index_felder == {"_leeren": (kern.INDEX_FELD[feld],)}
    gelesen = read_metadata(pdf)
    assert getattr(gelesen, attr) is None and gelesen.korrespondent == "Max Mustermann"


def test_setzen_ersetzt_und_zuruecksetzen_stellt_den_alten_wert_her(tmp_path):
    pdf = _pdf(tmp_path / "a.pdf", steuerjahr="2024", subject="Vertrag")
    assert kern.setzen(pdf, kern.STEUERJAHR, "2025").alt == "2024"
    assert kern.setzen(pdf, kern.KATEGORIE, "Rechnung").alt == "Vertrag"
    assert (read_metadata(pdf).steuerjahr, read_metadata(pdf).subject) == ("2025", "Rechnung")
    kern.zuruecksetzen(pdf, kern.STEUERJAHR, "2024")
    kern.zuruecksetzen(pdf, kern.KATEGORIE, "Vertrag")
    assert (read_metadata(pdf).steuerjahr, read_metadata(pdf).subject) == ("2024", "Vertrag")


def test_schlagwort_kommt_dazu_vorhandene_bleiben(tmp_path):
    pdf = _pdf(tmp_path / "a.pdf", keywords="rechnung", schlagwoerter="Haus")
    erg = kern.setzen(pdf, kern.SCHLAGWORT, "Steuer/Handwerker, haus")
    assert erg.status == "gesetzt" and erg.alt == "Haus"
    gelesen = read_metadata(pdf)
    assert gelesen.schlagwoerter == "Haus, Steuer/Handwerker"
    assert "rechnung" in gelesen.keywords  # automatische Stichwoerter bleiben
    assert erg.index_felder == {"schlagwoerter": gelesen.keywords}
    # schon vorhanden (Gross/klein egal): unveraendert
    assert kern.setzen(pdf, kern.SCHLAGWORT, "steuer/handwerker").status == "unveraendert"

    kern.zuruecksetzen(pdf, kern.SCHLAGWORT, "Haus")
    assert read_metadata(pdf).schlagwoerter == "Haus"
    # ohne Schlagwoerter vorher: alle wieder weg
    pdf2 = _pdf(tmp_path / "b.pdf")
    kern.setzen(pdf2, kern.SCHLAGWORT, "Haus")
    assert kern.zuruecksetzen(pdf2, kern.SCHLAGWORT, None).index_felder == {"_leeren": ("schlagwoerter",)}
    assert read_metadata(pdf2).schlagwoerter is None


def test_keine_pdf_und_unlesbare_datei_sind_fehler(tmp_path):
    docx = tmp_path / "brief.docx"
    docx.write_bytes(b"kein pdf")
    assert kern.setzen(docx, kern.STEUERJAHR, "2025").status == "fehler"
    kaputt = tmp_path / "kaputt.pdf"
    kaputt.write_bytes(b"%PDF-1.4 kaputt")
    assert kern.setzen(kaputt, kern.STEUERJAHR, "2025").status == "fehler"
    assert kern.zuruecksetzen(tmp_path / "fehlt.pdf", kern.STEUERJAHR, None).status == "fehler"


# --------------------------------------------------------------------------- Suchindex

def test_index_leert_spalten_ausdruecklich_aber_nicht_bei_leeren_standardwerten(tmp_path):
    pfad = tmp_path / "suche.db"
    dok_id = h.v1_datenbank(pfad)
    con = db.verbinde(pfad)
    try:
        db.ergaenze_schema(con)
        assert db.metadaten_setzen(con, dok_id, {"steuerjahr": "2025", "kategorie": "Rechnung",
                                                 "schlagwoerter": "Haus"})
        # leere Werte wie bei index_document ohne Angaben: nichts geht verloren
        db.metadaten_setzen(con, dok_id, {"steuerjahr": "", "kategorie": "", "schlagwoerter": ""})
        d = db.dokument(con, dok_id)
        assert (d["steuerjahr"], d["kategorie"], d["schlagwoerter"]) == ("2025", "Rechnung", "Haus")
        # ausdruecklich geleert (Strg+Z)
        assert db.metadaten_setzen(con, dok_id, {"_leeren": ("steuerjahr", "unbekannt")})
        d = db.dokument(con, dok_id)
        assert d["steuerjahr"] is None and d["kategorie"] == "Rechnung"
    finally:
        con.close()


# --------------------------------------------------------------------------- Ordneransicht

def test_kontextmenue_der_kachel_bietet_feld_fuer_alle_nur_bei_mehrfachauswahl(qtbot, hauptfenster, tmp_path):
    from src.gui.pdf_thumbnail import PDFThumbnailWidget

    win = hauptfenster
    a, b = _pdf(tmp_path / "a.pdf"), _pdf(tmp_path / "b.pdf")
    kachel = PDFThumbnailWidget(a)
    kachel.setParent(win)
    texte = lambda: [x.text() for x in kachel._build_context_menu().actions()]  # noqa: E731
    win.selected_pdfs = [a]
    kachel.selected = True
    assert not any(t.startswith("Feld für alle setzen") for t in texte())
    win.selected_pdfs = [a, b]
    assert "Feld für alle setzen (2)…" in texte()
    win.selected_pdfs = [a, b, tmp_path / "foto.jpg"]  # gezaehlt werden wie im Fenster nur die PDFs
    assert "Feld für alle setzen (2)…" in texte()
    ausgeloest = []
    kachel.feld_fuer_alle_requested.connect(lambda: ausgeloest.append(True))
    next(x for x in kachel._build_context_menu().actions() if x.text() == "Feld für alle setzen (2)…").trigger()
    assert ausgeloest == [True]


def test_hauptfenster_setzt_feld_fuer_alle_und_strg_z_nimmt_es_zurueck(qtbot, hauptfenster, tmp_path, monkeypatch):
    from src.gui import feld_fuer_alle as gui

    win = hauptfenster
    ordner = tmp_path / "Handwerker Ü"
    ordner.mkdir()
    a = _pdf(ordner / "a.pdf", steuerjahr="2024")
    b = _pdf(ordner / "b.pdf")
    c = _pdf(ordner / "c.pdf", steuerjahr="2025")
    bild = ordner / "foto.jpg"
    bild.write_bytes(b"\xff\xd8")
    gefragt = []

    def fragen(parent, anzahl, andere, auswahl):
        gefragt.append((anzahl, andere, auswahl["steuerjahr"][:1]))
        return kern.STEUERJAHR, "2025"

    monkeypatch.setattr(gui, "fragen", fragen)
    gui.ausfuehren(win, [a, b, c, bild])
    assert gefragt and gefragt[0][:2] == (3, 1)
    assert [read_metadata(p).steuerjahr for p in (a, b, c)] == ["2025", "2025", "2025"]
    assert meldungen.warten(10.0)
    assert win.db.suchindex.dokument_nach_pfad(str(b))["steuerjahr"] == "2025"
    eintrag = win._undo_stack[-1]
    assert eintrag["type"] == gui.UNDO_TYP and len(eintrag["aenderungen"]) == 2  # c hatte 2025 schon
    assert "1 hatten den Wert schon" in win.statusbar.currentMessage()
    assert win.undo_action.isEnabled()

    win.undo_last_action()
    assert [read_metadata(p).steuerjahr for p in (a, b, c)] == ["2024", None, "2025"]
    assert meldungen.warten(10.0)
    assert win.db.suchindex.dokument_nach_pfad(str(b))["steuerjahr"] is None
    assert win.db.suchindex.dokument_nach_pfad(str(a))["steuerjahr"] == "2024"
    assert not win._undo_stack


def test_abbrechen_und_auswahl_ohne_pdf_aendern_nichts(qtbot, hauptfenster, tmp_path, monkeypatch):
    from src.gui import feld_fuer_alle as gui

    win = hauptfenster
    a = _pdf(tmp_path / "a.pdf")
    monkeypatch.setattr(gui, "fragen", lambda *args: None)
    gui.ausfuehren(win, [a])
    assert read_metadata(a).steuerjahr is None and not win._undo_stack
    monkeypatch.setattr(gui, "fragen", lambda *args: pytest.fail("keine Rueckfrage ohne PDF"))
    gui.ausfuehren(win, [tmp_path / "brief.docx"])
    assert "keine PDF" in win.statusbar.currentMessage()


def test_kategorie_und_standort_kommen_in_die_vorschlagslisten(qtbot, hauptfenster, tmp_path, monkeypatch):
    from src.core import standort_original
    from src.core.metadata_choices import RECENT_CATEGORIES_KEY
    from src.gui import feld_fuer_alle as gui

    win = hauptfenster
    pdfs = [_pdf(tmp_path / "a.pdf"), _pdf(tmp_path / "b.pdf")]
    monkeypatch.setattr(gui, "fragen", lambda *args: (kern.KATEGORIE, "Hauskauf"))
    gui.ausfuehren(win, pdfs)
    assert win.config.get(RECENT_CATEGORIES_KEY)[0] == "Hauskauf"
    monkeypatch.setattr(gui, "fragen", lambda *args: (kern.STANDORT, "Ordner 7, Keller"))
    gui.ausfuehren(win, pdfs)
    assert standort_original.zuletzt(win.config) == "Ordner 7, Keller"
    assert [read_metadata(p).standort for p in pdfs] == ["Ordner 7, Keller"] * 2


def test_dialog_nennt_die_anzahl_und_prueft_den_wert(qtbot):
    from src.gui.feld_fuer_alle import FeldFuerAlleDialog

    dlg = FeldFuerAlleDialog(None, 30, 2, {kern.KATEGORIE: ["Rechnung"]})
    qtbot.addWidget(dlg)
    assert dlg.ok_knopf.text() == "Für 30 Dokumente setzen"
    assert dlg.feld() == kern.STEUERJAHR and dlg.ok_knopf.isEnabled()  # Vorjahr vorbelegt
    dlg.wert_combo.setEditText("20")
    assert not dlg.ok_knopf.isEnabled()
    dlg.feld_combo.setCurrentIndex(dlg.feld_combo.findData(kern.KATEGORIE))
    assert dlg.wert_combo.itemText(0) == "Rechnung" and not dlg.ok_knopf.isEnabled()
    dlg.wert_combo.setEditText("Hauskauf")
    assert dlg.ok_knopf.isEnabled() and dlg.wert() == "Hauskauf"


# --------------------------------------------------------------------------- Reiter „Suche“

@pytest.fixture
def view(qtbot, tmp_path):
    from src.gui.search_view import SearchView
    from src.utils.config import Config

    ablage = tmp_path / "Ablage"
    ablage.mkdir()
    for name in ("eins.pdf", "zwei.pdf", "drei.pdf"):
        _pdf(ablage / name)
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(ablage)], prioritaet=[str(ablage)])
    assert Indexer(konfig, synchron=True).lauf() == 0
    c = Config(config_path=tmp_path / "config-suche.json")
    c.set_search_config(konfig)
    v = SearchView(c)
    qtbot.addWidget(v)
    v.search_edit.setText("Handwerker")
    v._suche_starten()
    qtbot.waitUntil(lambda: len(v.karten()) == 3, timeout=10000)
    yield v
    v.shutdown()


def _klick(qtbot, karte, tasten=Qt.KeyboardModifier.NoModifier):
    qtbot.mouseClick(karte, Qt.MouseButton.LeftButton, tasten, QPoint(5, 5))


def test_suche_mehrfachauswahl_mit_strg_und_umschalt(qtbot, view):
    k = view.karten()
    _klick(qtbot, k[0])
    _klick(qtbot, k[2], Qt.KeyboardModifier.ControlModifier)
    assert view.markierte_karten() == [k[0], k[2]] and view.aktuelle_karte() is k[0]
    assert k[2].ist_ausgewaehlt() and not k[1].ist_ausgewaehlt()
    _klick(qtbot, k[2], Qt.KeyboardModifier.ControlModifier)  # wieder heraus
    assert view.markierte_karten() == [k[0]] and not k[2].ist_ausgewaehlt()
    _klick(qtbot, k[2], Qt.KeyboardModifier.ShiftModifier)
    assert view.markierte_karten() == k
    _klick(qtbot, k[1])  # einfacher Klick hebt die Markierung auf
    assert view.markierte_karten() == [k[1]] and not k[0].ist_ausgewaehlt()


def test_suche_kontextmenue_meldet_die_markierten_pfade(qtbot, view):
    k = view.karten()
    _klick(qtbot, k[0])
    menue_texte = [a.text() for a in view._aktionen_menue(k[0].dok).actions()]
    assert not any(t.startswith("Feld für alle setzen") for t in menue_texte)
    _klick(qtbot, k[1], Qt.KeyboardModifier.ControlModifier)
    gemeldet = []
    view.feld_fuer_alle_requested.connect(gemeldet.append)
    aktion = next(a for a in view._aktionen_menue(k[1].dok).actions() if a.text() == "Feld für alle setzen (2)…")
    aktion.trigger()
    assert [p.name for p in gemeldet[0]] == [k[0].dok["name"], k[1].dok["name"]]
    # Mails und Word-Dateien in der Auswahl zaehlen wie im Fenster nicht mit
    k[0].dok["typ"] = "mail"
    assert "Feld für alle setzen (1)…" in [a.text() for a in view._aktionen_menue(k[1].dok).actions()]


def test_suche_trefferkarte_zeigt_den_neuen_wert(qtbot, view):
    karte = view.karten()[0]
    view.metadaten_aktualisieren(Path(karte.dok["datei"]), {"steuerjahr": "2025"})
    assert "Steuerjahr 2025" in karte.metadaten_label.text()
    view.metadaten_aktualisieren(Path(karte.dok["datei"]), {"steuerjahr": None})
    assert "Steuerjahr" not in karte.metadaten_label.text()
