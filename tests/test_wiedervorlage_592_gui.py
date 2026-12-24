"""Wiedervorlage unabhängig von der automatischen Fristerkennung (#592)."""

from datetime import date

from src.core.pdf_metadata import PDFMetadata, read_metadata, write_metadata
from src.search import db
from src.search.indexer import Indexer
from src.search.meldungen import meldungen
from tests import helfer_suche as h
from tests.test_fristen_393_gui import cfg  # noqa: F401
from tests.test_notiz_298_gui import hauptfenster, panel_ohne_threads  # noqa: F401


def test_index_aus_xmp_mit_ueberfaelligen_und_stichtag(tmp_path):
    ablage = tmp_path / "Briefe"
    ablage.mkdir()
    for tag in ("2027-01-03", "2026-12-24", "2027-01-04", None):
        pfad = h.pdf_mit_text(ablage / f"{tag}.pdf", ["Vertrag zur Wartung"])
        if tag:
            assert write_metadata(pfad, PDFMetadata(wiedervorlage=tag, wiedervorlage_notiz="Änderung & Frist"))
            assert write_metadata(pfad, PDFMetadata(frist="2027-01-11"))
            assert read_metadata(pfad).wiedervorlage == tag
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(ablage)], prioritaet=[str(ablage)])
    assert Indexer(konfig, synchron=True).lauf() == 0
    con = db.verbinde(konfig.db_datei)
    try:
        erg = db.suche(con, "", wiedervorlage_bis="2027-01-03")
        assert [d["wiedervorlage"] for d in erg["treffer"]] == ["2026-12-24", "2027-01-03"]
        assert erg["treffer"][0]["wiedervorlage_notiz"] == "Änderung & Frist"
        assert db.suche(con, "Wartung", wiedervorlage_bis="2027-01-03")["gesamt"] == 2
        con.execute("DROP INDEX ix_dok_wiedervorlage")
        for spalte in db.WIEDERVORLAGE_SPALTEN:
            con.execute(f"ALTER TABLE dokumente DROP COLUMN {spalte}")
        assert db.suche(con, "", wiedervorlage_bis="2027-01-03")["gesamt"] == 0
        assert db.ergaenze_schema(con)
        assert not db.ergaenze_schema(con)
        assert db.suche(con, "Wartung")["gesamt"] == 4
    finally:
        con.close()


def test_vorschlag_aus_frist_und_vorrang_der_eigenen_wiedervorlage(qtbot, tmp_path, cfg, panel_ohne_threads):
    from src.gui.rename_dialog import RenameSuggestion

    pdf = h.pdf_mit_text(tmp_path / "Brief.pdf", ["Rechnung"])
    panel = panel_ohne_threads()
    qtbot.addWidget(panel)
    vorschlag = RenameSuggestion(name="Rechnung.pdf", reason="KI-Vorschlag", confidence=0.9,
                                 metadata={"frist": "2027-01-15"})
    panel.set_pdf(pdf_path=pdf, suggestions=[vorschlag], extracted_text="Rechnung", keywords=None)
    assert panel.get_metadata()["wiedervorlage"] == "2027-01-15"
    panel._apply_pdf_metadata(PDFMetadata(wiedervorlage="2027-01-08"))
    assert panel.get_metadata()["wiedervorlage"] == "2027-01-08"
    assert panel.get_metadata()["frist"] == "2027-01-15"


def test_speichern_suchen_startmeldung_und_entfernen(qtbot, hauptfenster, tmp_path, monkeypatch):
    win = hauptfenster
    panel = win.detail_panel
    monkeypatch.setattr(type(panel), "_start_metadata_reader", lambda self, pfad: None)
    monkeypatch.setattr(type(panel), "_vorschau_laden", lambda self, pfad: None)
    pdf = tmp_path / "Ablage" / "vertrag.pdf"
    panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Vertrag", keywords=["vertrag"])
    win.selected_pdf_keywords = ["vertrag"]
    heute = date.today().isoformat()
    feld = panel._metadata_inputs["wiedervorlage"]
    assert not panel._metadata_inputs["wiedervorlage_notiz"].isEnabled()
    feld.setText(heute)
    assert panel._metadata_inputs["wiedervorlage_notiz"].isEnabled()
    panel._metadata_inputs["wiedervorlage_notiz"].setText("Antwort prüfen")
    win._on_save_metadata_in_place()
    assert meldungen.warten(10.0)
    assert read_metadata(pdf).wiedervorlage_notiz == "Antwort prüfen"
    assert win.db.suchindex.suche("", wiedervorlage_bis=heute)["gesamt"] == 1
    view = win.search_view
    view.wiedervorlage_check.setChecked(True)
    zustand = view.suchzustand()
    assert zustand["wiedervorlage_bis"] == heute
    view.leeren()
    assert "wiedervorlage_bis" not in view.suchzustand()
    view.suchzustand_setzen(zustand)
    assert view.wiedervorlage_bis.isEnabled() and view._hat_filter()
    ergebnisse = []
    view.wiedervorlagen_pruefen(lambda _, erg: ergebnisse.append(erg))
    qtbot.waitUntil(lambda: bool(ergebnisse))
    win._wiedervorlagen_hinweis(0, ergebnisse[0])
    assert "fällig: 1" in win.statusbar.currentMessage()
    feld.setText("unlesbar")
    assert not panel.save_metadata_btn.isEnabled()
    assert "wiedervorlage" not in panel.mit_frist_leerung(panel.get_metadata())
    feld.clear()
    win._on_save_metadata_in_place()
    assert meldungen.warten(10.0)
    assert not panel._metadata_inputs["wiedervorlage_notiz"].text()
    assert read_metadata(pdf).wiedervorlage is None
    assert read_metadata(pdf).wiedervorlage_notiz is None
    assert win.db.suchindex.suche("", wiedervorlage_bis=heute)["gesamt"] == 0
