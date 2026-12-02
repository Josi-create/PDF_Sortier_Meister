"""Fristen aus Dokumenten (Issue #393): Feld „Frist“ im Detail-Panel, gespeichert in der PDF und im
Suchindex, von der KI bei der normalen Analyse mit ausgelesen, als Kalendertermin (.ics) zu
uebernehmen, im Reiter „Suche“ als Filter - alles nur mit eingeschaltetem Schalter (Standard aus).

Alle Dokumente, Namen und Fristen sind erfunden. Kein Test oeffnet ein Kalenderprogramm.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from src.core import fristen
from src.core.pdf_metadata import PDFMetadata, read_metadata, write_metadata
from src.ml.llm_provider import LLMConfig, LLMProvider
from src.search import db
from src.search.indexer import Indexer
from src.search.meldungen import meldungen
from tests import helfer_suche as h
from tests.test_notiz_298_gui import hauptfenster, panel_ohne_threads  # noqa: F401 - Fixtures


@pytest.fixture
def cfg(monkeypatch, tmp_path):
    """Eigene Konfiguration und Datenbank, nie die des Nutzers; die Fristen-Erkennung ist an."""
    from src.utils import config as cfg_mod
    from src.utils import database as db_mod
    from tests.conftest import patch_singletons

    c = cfg_mod.Config(config_path=tmp_path / "config-frist.json")
    c.set(fristen.KONFIG_SCHLUESSEL, True)
    database = db_mod.Database(db_path=str(tmp_path / "history-frist.db"))
    patch_singletons(monkeypatch, {"get_config": lambda: c, "get_database": lambda: database})
    return c


def _in_tagen(tage: int) -> str:
    return (date.today() + timedelta(days=tage)).isoformat()


# --------------------------------------------------------------------------- Schalter

def test_schalter_ist_im_standard_aus(cfg):
    from src.utils.config import Config

    assert Config.DEFAULTS[fristen.KONFIG_SCHLUESSEL] is False
    assert fristen.aktiv() is True
    cfg.set(fristen.KONFIG_SCHLUESSEL, False)
    assert fristen.aktiv() is False


def test_einstellungen_zeigen_und_speichern_den_schalter(qtbot, cfg):
    from src.gui.settings_dialog import SettingsDialog

    cfg.set(fristen.KONFIG_SCHLUESSEL, False)
    dialog = SettingsDialog()
    qtbot.addWidget(dialog)
    assert not dialog.fristen_erkennen_check.isChecked()
    dialog.fristen_erkennen_check.setChecked(True)
    dialog._save_settings()
    assert cfg.get(fristen.KONFIG_SCHLUESSEL) is True


# --------------------------------------------------------------------------- PDF

def test_frist_wird_in_der_pdf_gespeichert_bleibt_und_laesst_sich_entfernen(tmp_path):
    pdf = h.pdf_mit_text(tmp_path / "Bescheid Übungsstraße.pdf", ["Bescheid"])
    assert write_metadata(pdf, PDFMetadata(korrespondent="Finanzamt Musterstadt",
                                           frist="2026-12-15", frist_text="Einspruch bis"))
    gelesen = read_metadata(pdf)
    assert (gelesen.frist, gelesen.frist_text) == ("2026-12-15", "Einspruch bis")

    # ein anderer Schreibweg ohne das Feld laesst die Frist stehen
    assert write_metadata(pdf, PDFMetadata(steuerjahr="2026"))
    assert read_metadata(pdf).frist == "2026-12-15"

    # nur der Text geleert: die Frist bleibt
    assert write_metadata(pdf, PDFMetadata(frist="2026-12-15", frist_text=""))
    gelesen = read_metadata(pdf)
    assert gelesen.frist == "2026-12-15" and gelesen.frist_text is None

    # "" entfernt die Frist samt Text, die uebrigen Felder bleiben
    assert write_metadata(pdf, PDFMetadata(frist="2026-12-15", frist_text="Zahlung bis"))
    assert write_metadata(pdf, PDFMetadata(frist=""))
    gelesen = read_metadata(pdf)
    assert gelesen.frist is None and gelesen.frist_text is None
    assert gelesen.korrespondent == "Finanzamt Musterstadt" and gelesen.steuerjahr == "2026"


# --------------------------------------------------------------------------- KI

class _StubProvider(LLMProvider):
    def _initialize_client(self): pass
    def classify_document(self, *a, **kw): pass
    def suggest_filename(self, *a, **kw): pass
    def is_available(self): return True
    def answer_with_context(self, *a, **kw): return ""


@pytest.fixture
def provider():
    return _StubProvider(LLMConfig(api_key="dummy", model="dummy"))


def test_prompt_fragt_die_frist_nur_bei_eingeschaltetem_schalter_ab(cfg, provider):
    an = provider._build_filename_prompt(text="Bitte zahlen Sie bis 15.12.2026.", current_filename="scan.pdf")
    assert '"frist": "JJJJ-MM-TT' in an and '"frist_text":' in an
    assert "9. Frist:" in an and "nichts ausrechnen" in an

    cfg.set(fristen.KONFIG_SCHLUESSEL, False)
    aus = provider._build_filename_prompt(text="Bitte zahlen Sie bis 15.12.2026.", current_filename="scan.pdf")
    assert '"frist"' not in aus and "9. Frist:" not in aus


def test_antwort_der_ki_liefert_frist_als_iso_datum_und_kurzen_text(provider):
    text = ('{"filename":"x.pdf","metadata":{"datum":"01.12.2026","frist":"15.12.2026",'
            '"frist_text":" Einspruch  bis: "}}')
    data, err = provider._parse_json_response(text)
    assert err is None
    assert data["metadata"] == {"buchungsdatum": "2026-12-01", "frist": "2026-12-15", "frist_text": "Einspruch bis"}

    # andere Schluesselnamen kleiner Modelle
    data, _ = provider._parse_json_response('{"metadata":{"deadline":"2026-12-15","frist_art":"Zahlung bis"}}')
    assert data["metadata"] == {"frist": "2026-12-15", "frist_text": "Zahlung bis"}


@pytest.mark.parametrize("metadata", [
    '{"frist":"UNBEKANNT","frist_text":"UNBEKANNT"}',
    '{"frist":"innerhalb eines Monats","frist_text":"Einspruch bis"}',  # kein Tag: auch kein Text
    '{"frist_text":"Zahlung bis"}',
])
def test_antwort_der_ki_ohne_lesbaren_tag_ergibt_keine_frist(provider, metadata):
    data, err = provider._parse_json_response('{"filename":"x.pdf","metadata":' + metadata + "}")
    assert err is None and data["metadata"] == {}


# --------------------------------------------------------------------------- Kalendertermin

def test_ics_ist_ein_ganztaegiger_termin_mit_erinnerung_am_vortag():
    jetzt = datetime(2026, 12, 2, 9, 30, tzinfo=timezone.utc)
    titel = fristen.termin_titel("Einspruch bis:", "Finanzamt Musterstadt", "egal.pdf")
    assert titel == "Einspruch bis: Finanzamt Musterstadt"
    text = fristen.ics_inhalt("2026-12-31", titel, "Dokument: Bescheid; Müller, Ärger.pdf\nOrdner: C:\\Ablage",
                              "bescheid.pdf", jetzt=jetzt)
    assert text.endswith("\r\n") and "\n" not in text.replace("\r\n", "")
    zeilen = text.replace("\r\n ", "").split("\r\n")  # umbrochene Zeilen wieder zusammensetzen
    assert zeilen[0] == "BEGIN:VCALENDAR" and zeilen[-2] == "END:VCALENDAR"
    assert "DTSTART;VALUE=DATE:20261231" in zeilen
    assert "DTEND;VALUE=DATE:20270101" in zeilen  # der Folgetag, auch ueber den Jahreswechsel
    assert "DTSTAMP:20261202T093000Z" in zeilen
    assert "SUMMARY:Einspruch bis: Finanzamt Musterstadt" in zeilen
    assert "DESCRIPTION:Dokument: Bescheid\\; Müller\\, Ärger.pdf\\nOrdner: C:\\\\Ablage" in zeilen
    alarm = zeilen[zeilen.index("BEGIN:VALARM"):zeilen.index("END:VALARM")]
    assert "TRIGGER:-PT15H" in alarm and "ACTION:DISPLAY" in alarm  # 9 Uhr am Vortag
    # keine Zeile laenger als 75 Bytes (RFC 5545)
    assert all(len(z.encode("utf-8")) <= 75 for z in text.split("\r\n"))

    # dieselbe Datei und Frist: dieselbe Kennung des Termins; andere Frist: eine andere
    uid = next(z for z in zeilen if z.startswith("UID:"))
    assert uid in fristen.ics_inhalt("2026-12-31", "anderer Titel", kennung="bescheid.pdf")
    assert uid not in fristen.ics_inhalt("2027-01-15", titel, kennung="bescheid.pdf")


def test_ics_titel_ohne_text_und_ohne_korrespondent():
    assert fristen.termin_titel("", "", "2026-12-01_Rechnung_Strom.pdf") == "Frist: 2026-12-01_Rechnung_Strom"
    assert fristen.termin_titel("", "", "") == "Frist"
    with pytest.raises(ValueError):
        fristen.ics_inhalt("bald", "Titel")


def test_ics_datei_bekommt_einen_gueltigen_dateinamen(tmp_path):
    datei = fristen.ics_datei("2026-12-15", 'Zahlung bis: Müller & Söhne / "Heizöl" <Rate 2>?', ordner=tmp_path)
    assert datei.parent == tmp_path and datei.suffix == ".ics"
    assert datei.name.startswith("2026-12-15 Zahlung bis Müller & Söhne")
    assert not set('<>:"/\\|?*') & set(datei.name)
    assert datei.read_bytes().startswith(b"BEGIN:VCALENDAR\r\n")
    assert "Müller".encode("utf-8") in datei.read_bytes()


# --------------------------------------------------------------------------- Detail-Panel

def test_panel_zeigt_die_zeile_frist_nur_mit_schalter(qtbot, tmp_path, cfg, panel_ohne_threads):
    DetailPanel = panel_ohne_threads
    pdf = h.pdf_mit_text(tmp_path / "a.pdf", ["Bescheid"])
    assert write_metadata(pdf, PDFMetadata(korrespondent="Finanzamt Musterstadt",
                                           frist="2026-12-15", frist_text="Einspruch bis"))
    cfg.set(fristen.KONFIG_SCHLUESSEL, False)
    panel = DetailPanel()
    qtbot.addWidget(panel)
    panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Bescheid", keywords=None)
    panel._on_pdf_metadata_read(pdf, read_metadata(pdf))
    feld = panel._metadata_inputs["frist"]
    assert feld.parentWidget().isHidden() and panel.frist_kalender_btn.parentWidget().isHidden()
    # ausgeschaltet: die Frist der Datei wird weder gezeigt noch angefasst
    assert "frist" not in panel.get_metadata()
    assert panel.mit_frist_leerung(panel.get_metadata()) == panel.get_metadata()
    assert not panel.hat_gespeicherte_frist() and panel.frist_termin() is None

    # in den Einstellungen eingeschaltet: Zeile erscheint
    cfg.set(fristen.KONFIG_SCHLUESSEL, True)
    panel.refresh_settings()
    assert not feld.isHidden() and not panel.frist_kalender_btn.parentWidget().isHidden()
    panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Bescheid", keywords=None)
    panel._on_pdf_metadata_read(pdf, read_metadata(pdf))
    assert feld.text() == "2026-12-15" and panel._metadata_inputs["frist_text"].text() == "Einspruch bis"
    assert panel.hat_gespeicherte_frist()
    assert panel._metadata_source == "pdf" and not panel.save_metadata_btn.isEnabled()


def test_panel_frist_eingeben_aendern_und_leeren(qtbot, tmp_path, cfg, panel_ohne_threads):
    DetailPanel = panel_ohne_threads
    pdf = h.pdf_mit_text(tmp_path / "a.pdf", ["Rechnung"])
    assert write_metadata(pdf, PDFMetadata(frist="2026-12-15", frist_text="Zahlung bis"))
    panel = DetailPanel()
    qtbot.addWidget(panel)
    panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Rechnung", keywords=None)
    panel._on_pdf_metadata_read(pdf, read_metadata(pdf))
    feld, text = panel._metadata_inputs["frist"], panel._metadata_inputs["frist_text"]
    assert panel.frist_kalender_btn.isEnabled()

    # freie Eingabe wie beim Datum; gespeichert wird JJJJ-MM-TT
    feld.setText("3.1.27")
    assert panel.get_metadata()["frist"] == "2027-01-03" and panel.save_metadata_btn.isEnabled()
    feld.editingFinished.emit()
    assert feld.text() == "2027-01-03"

    # unlesbar: keine Frist, kein Termin, der Text allein wird nicht gespeichert
    feld.setText("bald")
    assert "frist" not in panel.get_metadata() and "frist_text" not in panel.get_metadata()
    assert not panel.frist_kalender_btn.isEnabled()

    # nur den Text geleert: der Text wird entfernt, die Frist bleibt
    feld.setText("2026-12-15")
    text.setText("")
    assert panel.mit_frist_leerung(panel.get_metadata()) == {"frist": "2026-12-15", "frist_text": ""}

    # Feld geleert: beim Speichern heisst das "entfernen"
    feld.setText("")
    assert panel.mit_frist_leerung(panel.get_metadata()) == {"frist": ""}

    # naechstes Dokument: die Frist des vorigen steht nicht mehr im Feld
    feld.setText("2026-12-15")
    andere = h.pdf_mit_text(tmp_path / "b.pdf", ["Brief"])
    panel.set_pdf(pdf_path=andere, suggestions=[], extracted_text="Brief", keywords=None)
    assert feld.text() == "" and text.text() == "" and not panel.frist_kalender_btn.isEnabled()
    panel.clear()
    assert not panel.frist_kalender_btn.isEnabled()


def test_panel_uebernimmt_die_frist_der_ki(qtbot, tmp_path, cfg, panel_ohne_threads):
    from src.gui.rename_dialog import RenameSuggestion

    DetailPanel = panel_ohne_threads
    pdf = h.pdf_mit_text(tmp_path / "scan.pdf", ["Rechnung, zahlbar bis 15.12.2026"])
    panel = DetailPanel()
    qtbot.addWidget(panel)
    vorschlag = RenameSuggestion(
        name="2026-12-01_Rechnung_Stadtwerke.pdf", reason="KI-Vorschlag", confidence=0.9,
        metadata={"korrespondent": "Stadtwerke Musterstadt", "frist": "2026-12-15", "frist_text": "Zahlung bis"})
    panel.set_pdf(pdf_path=pdf, suggestions=[vorschlag], extracted_text="Rechnung", keywords=None)
    assert panel._metadata_inputs["frist"].text() == "2026-12-15"
    assert panel.get_metadata()["frist_text"] == "Zahlung bis"
    assert panel._metadata_source == "llm"


def test_knopf_in_den_kalender_meldet_den_termin(qtbot, tmp_path, cfg, panel_ohne_threads):
    DetailPanel = panel_ohne_threads
    ordner = tmp_path / "Ablage Büro"
    ordner.mkdir()
    pdf = h.pdf_mit_text(ordner / "scan.pdf", ["Bescheid"])
    panel = DetailPanel()
    qtbot.addWidget(panel)
    panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Bescheid", keywords=None)
    termine = []
    panel.frist_kalender_requested.connect(termine.append)

    assert not panel.frist_kalender_btn.isEnabled()
    panel.frist_kalender_btn.click()
    assert termine == []

    panel._metadata_inputs["frist"].setText("15.12.2026")
    panel._metadata_inputs["frist_text"].setText("Einspruch bis")
    panel._metadata_inputs["korrespondent"].setText("Finanzamt Musterstadt")
    panel.name_input.setText("2026-12-01_Bescheid")
    assert panel.frist_kalender_btn.isEnabled()
    panel.frist_kalender_btn.click()
    assert len(termine) == 1
    termin = termine[0]
    assert termin["frist"] == "2026-12-15"
    assert termin["titel"] == "Einspruch bis: Finanzamt Musterstadt"
    assert "2026-12-01_Bescheid.pdf" in termin["beschreibung"] and "Ablage Büro" in termin["beschreibung"]


# --------------------------------------------------------------------------- Hauptfenster

def test_hauptfenster_schreibt_die_ics_datei_und_oeffnet_sie(qtbot, hauptfenster, tmp_path, monkeypatch):
    from src.utils import platform_paths

    win = hauptfenster
    geoeffnet = []
    monkeypatch.setattr(platform_paths, "open_with_default_app", geoeffnet.append)
    monkeypatch.setattr(fristen.tempfile, "gettempdir", lambda: str(tmp_path / "temp"))

    termin = {"frist": "2026-12-15", "titel": "Zahlung bis: Stadtwerke Musterstadt",
              "beschreibung": "Dokument: rechnung.pdf", "kennung": "rechnung.pdf"}
    win.detail_panel.frist_kalender_requested.emit(termin)
    assert len(geoeffnet) == 1
    datei = geoeffnet[0]
    assert datei.suffix == ".ics" and tmp_path in datei.parents
    inhalt = datei.read_text(encoding="utf-8")
    assert "DTSTART;VALUE=DATE:20261215" in inhalt and "SUMMARY:Zahlung bis: Stadtwerke Musterstadt" in inhalt
    assert "15.12.2026" in win.statusbar.currentMessage()

    # kein Kalenderprogramm: Meldung statt Absturz
    def kein_programm(_pfad):
        raise OSError("keine Anwendung zugeordnet")

    monkeypatch.setattr(platform_paths, "open_with_default_app", kein_programm)
    win.detail_panel.frist_kalender_requested.emit(termin)
    assert "Kalenderprogramm" in win.statusbar.currentMessage()


def test_metadaten_speichern_schreibt_und_entfernt_die_frist(qtbot, hauptfenster, tmp_path, monkeypatch):
    win = hauptfenster
    monkeypatch.setattr(type(win.detail_panel), "_start_metadata_reader", lambda self, pfad: None)
    monkeypatch.setattr(type(win.detail_panel), "_vorschau_laden", lambda self, pfad: None)
    win.config.set(fristen.KONFIG_SCHLUESSEL, True)
    win.detail_panel.refresh_settings()

    pdf = tmp_path / "Ablage" / "vertrag.pdf"
    frist = _in_tagen(10)
    win.detail_panel.set_pdf(pdf_path=pdf, suggestions=[], extracted_text="Vertrag", keywords=["vertrag"])
    win.selected_pdf_keywords = ["vertrag"]
    win.detail_panel._metadata_inputs["frist"].setText(frist)
    win.detail_panel._metadata_inputs["frist_text"].setText("Kündigung bis")
    win._on_save_metadata_in_place()
    gelesen = read_metadata(pdf)
    assert (gelesen.frist, gelesen.frist_text) == (frist, "Kündigung bis")
    assert meldungen.warten(10.0)
    dok = win.db.suchindex.dokument_nach_pfad(str(pdf))
    assert (dok["frist"], dok["frist_text"]) == (frist, "Kündigung bis")
    assert win.db.suchindex.suche("", frist_tage=30)["gesamt"] == 1
    assert not win.detail_panel.save_metadata_btn.isEnabled() and win.detail_panel.hat_gespeicherte_frist()

    # ein anderer Schreibweg ohne das Feld laesst die Frist stehen
    win._write_pdf_metadata(pdf, pdf.name, ["vertrag"], {"korrespondent": "Wartungsdienst Muster"})
    assert read_metadata(pdf).frist == frist
    assert meldungen.warten(10.0)
    assert win.db.suchindex.dokument_nach_pfad(str(pdf))["frist"] == frist

    # Feld leeren und speichern: Frist und Text weg, in der PDF und im Index
    win.detail_panel._metadata_inputs["frist"].setText("")
    win._on_save_metadata_in_place()
    gelesen = read_metadata(pdf)
    assert gelesen.frist is None and gelesen.frist_text is None
    assert meldungen.warten(10.0)
    dok = win.db.suchindex.dokument_nach_pfad(str(pdf))
    assert not dok["frist"] and not dok["frist_text"]
    assert win.db.suchindex.suche("", frist_tage=30)["gesamt"] == 0


# --------------------------------------------------------------------------- Suchindex

@pytest.fixture
def index_konfig(tmp_path):
    """Vier erfundene Dokumente: Frist in 3 und in 20 Tagen, in 45 Tagen, abgelaufen; eins ohne Frist."""
    ablage = tmp_path / "Ablage Büro"
    ablage.mkdir()
    for name, tage, text in (("bescheid.pdf", 20, "Einspruch bis"), ("strom.pdf", 3, "Zahlung bis"),
                             ("spaeter.pdf", 45, "Kündigung bis"), ("alt.pdf", -5, "Zahlung bis")):
        pdf = h.pdf_mit_text(ablage / name, ["Rechnung Abschlag " + name])
        assert write_metadata(pdf, PDFMetadata(korrespondent="Muster GmbH", frist=_in_tagen(tage), frist_text=text))
    h.pdf_mit_text(ablage / "ohne.pdf", ["Rechnung Abschlag ohne Frist"])
    konfig = h.konfig_fuer(tmp_path, wurzeln=[str(ablage)], prioritaet=[str(ablage)])
    assert Indexer(konfig, synchron=True).lauf() == 0
    return konfig


def test_indexlauf_liest_die_frist_und_der_filter_findet_die_naechsten_30_tage(index_konfig):
    con = db.verbinde(index_konfig.db_datei, nur_lesen=True)
    try:
        erg = db.suche(con, "", frist_tage=30)
        # ohne Suchbegriff: die naechste Frist zuerst; abgelaufene und spaetere fehlen
        assert [t["name"] for t in erg["treffer"]] == ["strom.pdf", "bescheid.pdf"]
        assert erg["treffer"][0]["frist"] == _in_tagen(3) and erg["treffer"][0]["frist_text"] == "Zahlung bis"
        # mit Suchbegriff und zusammen mit anderen Filtern
        assert db.suche(con, "Abschlag", frist_tage=30)["gesamt"] == 2
        assert db.suche(con, "Abschlag")["gesamt"] == 5
        assert db.suche(con, "", frist_tage=30, korrespondent="Niemand")["gesamt"] == 0
        # heute und der 30. Tag zaehlen mit
        assert fristen.filter_grenzen(30, date(2026, 12, 2)) == ("2026-12-02", "2027-01-01")
    finally:
        con.close()


def test_bestehender_index_bekommt_die_spalten_ohne_neuaufbau(tmp_path):
    pfad = tmp_path / "suche.db"
    dok_id = h.v1_datenbank(pfad)
    con = db.verbinde(pfad)
    try:
        db.ergaenze_schema(con)
        con.execute("DROP INDEX ix_dok_frist")
        for spalte in db.FRIST_SPALTEN:
            con.execute(f"ALTER TABLE dokumente DROP COLUMN {spalte}")
        con.commit()
        # Index noch ohne die Spalten (nur lesend geoeffnet): der Filter findet nichts, kein Fehler
        assert db.schema_stand(con) == 2
        assert db.suche(con, "", frist_tage=30) == {"treffer": [], "gesamt": 0, "mehr": False, "abfrage": "",
                                                    "dauer_ms": 0}

        assert db.ergaenze_schema(con) is True
        assert db.ergaenze_schema(con) is False
        assert db.metadaten_setzen(con, dok_id, {"frist": _in_tagen(1), "frist_text": "Zahlung bis"})
        assert db.suche(con, "", frist_tage=30)["gesamt"] == 1
        # kein ganzer Tag: wird nicht als Frist abgelegt
        assert db.metadaten_setzen(con, dok_id, {"korrespondent": "Muster GmbH", "frist": "bald"})
        assert db.dokument(con, dok_id)["frist"] is None and db.dokument(con, dok_id)["frist_text"] is None
        # eine allein geleerte Frist verschwindet samt Text
        assert db.metadaten_setzen(con, dok_id, {"frist": _in_tagen(1), "frist_text": "Zahlung bis"})
        assert db.metadaten_setzen(con, dok_id, {"frist": ""})
        assert db.dokument(con, dok_id)["frist"] is None and db.dokument(con, dok_id)["frist_text"] is None
        assert db.dokument(con, dok_id)["korrespondent"] == "Muster GmbH"
    finally:
        con.close()


# --------------------------------------------------------------------------- Reiter „Suche“

@pytest.fixture
def view(qtbot, tmp_path, index_konfig):
    from src.gui.search_view import SearchView
    from src.utils.config import Config

    c = Config(config_path=tmp_path / "config-suche.json")
    c.set_search_config(index_konfig)
    c.set(fristen.KONFIG_SCHLUESSEL, True)
    v = SearchView(c)
    qtbot.addWidget(v)
    yield v
    v.shutdown()


def test_suche_filter_frist_in_den_naechsten_30_tagen(qtbot, view):
    assert not view.frist_check.isHidden() and "30" in view.frist_check.text()
    assert "frist_tage" not in view._filter_argumente()
    view.frist_check.setChecked(True)
    assert view._filter_argumente()["frist_tage"] == 30 and view._hat_filter()
    view._suche_starten()
    qtbot.waitUntil(lambda: len(view.karten()) == 2, timeout=10000)
    assert [k.dok["name"] for k in view.karten()] == ["strom.pdf", "bescheid.pdf"]

    # gespeicherte Suche merkt sich den Filter; "Suche leeren" setzt ihn zurueck
    zustand = view.suchzustand()
    assert zustand["frist_tage"] == 30
    view.leeren()
    assert not view.frist_check.isChecked() and view.karten() == []
    view.suchzustand_setzen(zustand)
    assert view.frist_check.isChecked()

    # Erkennung ausgeschaltet: Filter verschwindet und gilt nicht weiter
    view.config.set(fristen.KONFIG_SCHLUESSEL, False)
    view.refresh_settings()
    assert view.frist_check.isHidden() and not view.frist_check.isChecked()
    assert "frist_tage" not in view._filter_argumente()
    view.suchzustand_setzen(zustand)
    assert not view.frist_check.isChecked()


def test_trefferzeile_nennt_die_frist():
    from src.gui.search_view import metadaten_zeile

    zeile = metadaten_zeile({"korrespondent": "Finanzamt Musterstadt", "frist": "2026-12-15",
                             "frist_text": "Einspruch bis"})
    assert zeile == "Finanzamt Musterstadt · Frist 15.12.2026 (Einspruch bis)"
    assert metadaten_zeile({"korrespondent": "Muster GmbH", "frist": None}) == "Muster GmbH"
