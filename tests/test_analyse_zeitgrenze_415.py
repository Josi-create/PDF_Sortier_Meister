"""Issue #415: Zeitgrenze fuer die Analyse beim Klick, und ein Klick ueberholt die Vorab-Analyse.

- ``extract._tesseract_lauf`` beendet Tesseract, wenn die Frist ablaeuft oder abgebrochen wird.
- ``extract.pdf_ocr`` liefert den bis dahin erkannten Text und nennt die fehlenden Seiten.
- ``PDFAnalyzer`` merkt sich die Seiten (Zeitgrenze) bzw. bricht ab (Ueberholen).
- ``PDFAnalysisWorker`` stellt eine ueberholte Vorab-Analyse wieder an.
- Der Detailbereich sagt, welche Seiten in den Vorschlaegen fehlen.
"""

import subprocess
import sys
import time

import pytest

import helfer_suche as h
from src.core import pdf_analyzer
from src.core.pdf_cache import PDFAnalysisResult, PDFAnalysisWorker
from src.search import extract

CFG = {"tesseract": "tesseract-fake", "tessdata": None, "sprachen": "deu", "dpi": 300}
LANGSAM = [sys.executable, "-c", "import sys, time; sys.stdin.buffer.read(); time.sleep(120)"]
SCHNELL = [sys.executable, "-c",
           "import sys; d = sys.stdin.buffer.read(); sys.stdout.write('bytes ' + str(len(d)))"]


# --- Tesseract-Aufruf ---------------------------------------------------------

def test_tesseract_lauf_ohne_frist_wie_bisher(monkeypatch):
    aufrufe = []

    def fake_run(args, **kw):
        aufrufe.append(kw)
        return subprocess.CompletedProcess(args, 0, stdout=b"ok", stderr=b"")

    monkeypatch.setattr(extract.subprocess, "run", fake_run)
    r = extract._tesseract_lauf(["t"], b"png", {}, dict(CFG))
    assert r.stdout == b"ok" and aufrufe[0]["timeout"] == 600 and aufrufe[0]["input"] == b"png"


def test_tesseract_lauf_mit_frist_liefert_ergebnis():
    cfg = {**CFG, "frist": time.monotonic() + 120}
    r = extract._tesseract_lauf(SCHNELL, b"x" * 300_000, None, cfg)
    assert r.returncode == 0 and r.stdout == b"bytes 300000"


def test_tesseract_lauf_bricht_an_der_frist_ab():
    cfg = {**CFG, "frist": time.monotonic() + 0.5}
    t0 = time.monotonic()
    with pytest.raises(extract.OcrAbbruch) as e:
        extract._tesseract_lauf(LANGSAM, b"png", None, cfg)
    assert e.value.grund == "zeit"
    assert time.monotonic() - t0 < 60  # Tesseract wurde beendet, nicht abgewartet


def test_tesseract_lauf_bricht_auf_wunsch_ab():
    start = time.monotonic()
    cfg = {**CFG, "abbrechen": lambda: time.monotonic() - start > 0.5}
    with pytest.raises(extract.OcrAbbruch) as e:
        extract._tesseract_lauf(LANGSAM, b"png", None, cfg)
    assert e.value.grund == "abbruch"
    assert time.monotonic() - start < 60


# --- pdf_ocr --------------------------------------------------------------------

def test_pdf_ocr_zeitgrenze_behaelt_erkannte_seiten(tmp_path, monkeypatch):
    p = h.pdf_mit_bild(tmp_path / "scan.pdf", seiten=4)
    aufrufe = []

    def lauf(args, png, env, cfg):
        aufrufe.append(args)
        if len(aufrufe) == 2:
            raise extract.OcrAbbruch("zeit")
        return subprocess.CompletedProcess(args, 0, stdout=b"Seite eins", stderr=b"")

    monkeypatch.setattr(extract, "_tesseract_lauf", lauf)
    erg = extract.pdf_ocr(str(p), [1, 2, 3, 9], {**CFG, "frist": time.monotonic() + 120})
    assert erg["texte"] == {1: "Seite eins"}
    assert erg["abbruch"] == "zeit" and erg["nicht_erkannt"] == [2, 3]
    assert erg["fehler"] is None and len(aufrufe) == 2


def test_pdf_ocr_abgelaufene_frist_startet_tesseract_nicht(tmp_path, monkeypatch):
    p = h.pdf_mit_bild(tmp_path / "scan.pdf", seiten=2)
    monkeypatch.setattr(extract, "_tesseract_lauf", lambda *a, **k: pytest.fail("darf nicht starten"))
    erg = extract.pdf_ocr(str(p), [1, 2], {**CFG, "frist": time.monotonic() - 1})
    assert erg["texte"] == {} and erg["abbruch"] == "zeit" and erg["nicht_erkannt"] == [1, 2]


def test_pdf_ocr_ohne_frist_meldet_keinen_abbruch(tmp_path, monkeypatch):
    p = h.pdf_mit_bild(tmp_path / "scan.pdf", seiten=1)
    monkeypatch.setattr(extract.subprocess, "run",
                        lambda args, **kw: subprocess.CompletedProcess(args, 0, stdout=b"Text", stderr=b""))
    erg = extract.pdf_ocr(str(p), [1], dict(CFG))
    assert erg["texte"] == {1: "Text"} and erg["abbruch"] is None and erg["nicht_erkannt"] == []


# --- PDFAnalyzer ----------------------------------------------------------------

@pytest.fixture
def ohne_index(monkeypatch):
    monkeypatch.setattr(pdf_analyzer, "suchindex_fuer_analyse", lambda: None)
    monkeypatch.setattr(pdf_analyzer, "ocr_einstellungen_fuer_analyse", lambda: dict(CFG))


def test_analyzer_zeitgrenze_text_bis_dahin_und_fehlende_seiten(tmp_path, monkeypatch, ohne_index):
    p = h.pdf_mit_bild(tmp_path / "scan.pdf", seiten=3)
    gesehen = {}

    def pdf_ocr(pfad, seiten, cfg):
        gesehen.update(cfg)
        return {"texte": {1: "Rechnung von Max Mustermann"}, "fehler": None,
                "abbruch": "zeit", "nicht_erkannt": [2, 3]}

    monkeypatch.setattr(extract, "pdf_ocr", pdf_ocr)
    with pdf_analyzer.PDFAnalyzer(p) as analyzer:
        analyzer.ocr_frist_s = 180.0
        t0 = time.monotonic()
        text = analyzer.extract_text()
        assert text == "Rechnung von Max Mustermann"
        assert analyzer.ocr_ohne_seiten == [2, 3]
    assert t0 + 170 < gesehen["frist"] < time.monotonic() + 190
    assert "abbrechen" not in gesehen


def test_analyzer_ohne_zeitgrenze_setzt_keine_frist(tmp_path, monkeypatch, ohne_index):
    p = h.pdf_mit_bild(tmp_path / "scan.pdf", seiten=1)
    gesehen = {}

    def pdf_ocr(pfad, seiten, cfg):
        gesehen.update(cfg)
        return {"texte": {1: "Text"}, "fehler": None}

    monkeypatch.setattr(extract, "pdf_ocr", pdf_ocr)
    with pdf_analyzer.PDFAnalyzer(p) as analyzer:
        assert analyzer.extract_text() == "Text"
        assert analyzer.ocr_ohne_seiten == []
    assert "frist" not in gesehen and "abbrechen" not in gesehen


def test_analyzer_abbruch_loest_analyse_abgebrochen_aus(tmp_path, monkeypatch, ohne_index):
    p = h.pdf_mit_bild(tmp_path / "scan.pdf", seiten=2)
    monkeypatch.setattr(extract, "pdf_ocr", lambda pfad, seiten, cfg: {
        "texte": {1: "Text"}, "fehler": None, "abbruch": "abbruch", "nicht_erkannt": [2]})
    with pdf_analyzer.PDFAnalyzer(p) as analyzer:
        analyzer.ocr_abbrechen = lambda: True
        with pytest.raises(pdf_analyzer.AnalyseAbgebrochen):
            analyzer.extract_text()


# --- Worker: Klick ueberholt Vorab-Analyse ---------------------------------------

def test_klick_markiert_laufende_vorab_analyse_zum_ueberholen(tmp_path):
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    w = PDFAnalysisWorker()
    w._current_pdf, w._current_priority = a, 10      # a laeuft als Vorab-Analyse
    w.add_background(b)
    assert not w._ueberholen.is_set()                # Vorab ueberholt Vorab nicht
    w.add_urgent(a)
    assert not w._ueberholen.is_set()                # dieselbe Datei: laeuft ja schon
    w.add_urgent(b)
    assert w._ueberholen.is_set()

    w = PDFAnalysisWorker()
    w._current_pdf, w._current_priority = a, 1       # a wurde selbst angeklickt
    w.add_urgent(b)
    assert not w._ueberholen.is_set()

    w = PDFAnalysisWorker()                          # nichts laeuft
    w.add_urgent(b)
    assert not w._ueberholen.is_set()


class _AnalyzerAttrappe:
    """Erste Analyse von ``a.pdf`` haengt in der Texterkennung, bis abgebrochen wird."""

    haengt = None      # threading.Event: gesetzt, sobald a.pdf in der Texterkennung steht
    versuche: list = []

    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.ocr_frist_s = None
        self.ocr_abbrechen = None
        self.ocr_ohne_seiten = [3, 4] if pdf_path.name == "b.pdf" else []
        self.ocr_lesbarkeit = None
        self.page_count = 1
        self.ocr_used = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_text(self):
        type(self).versuche.append((self.pdf_path.name, self.ocr_frist_s))
        erster_versuch_a = [n for n, _ in self.versuche].count("a.pdf") == 1
        if self.pdf_path.name == "a.pdf" and erster_versuch_a:
            self.haengt.set()
            ende = time.monotonic() + 30
            while time.monotonic() < ende:
                if self.ocr_abbrechen():
                    raise pdf_analyzer.AnalyseAbgebrochen(str(self.pdf_path))
                time.sleep(0.01)
            raise AssertionError("Vorab-Analyse wurde nicht ueberholt")
        return f"Text {self.pdf_path.name}"

    def extract_keywords(self):
        return []

    def extract_dates(self):
        return []


def test_angeklickte_datei_ueberholt_laufende_vorab_analyse(qapp, tmp_path, monkeypatch):
    import threading

    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(b"%PDF-1.4")
    b.write_bytes(b"%PDF-1.4")
    _AnalyzerAttrappe.haengt = threading.Event()
    _AnalyzerAttrappe.versuche = []
    monkeypatch.setattr(pdf_analyzer, "PDFAnalyzer", _AnalyzerAttrappe)

    fertig, fehler = [], []
    w = PDFAnalysisWorker()
    w.analysis_complete.connect(lambda pfad, result: fertig.append((pfad.name, result)))
    w.analysis_error.connect(lambda pfad, text: fehler.append(text))
    w.start()
    try:
        w.add_background(a)
        assert _AnalyzerAttrappe.haengt.wait(20)     # a steht in der Texterkennung
        w.add_urgent(b)                              # der Nutzer klickt b an
        ende = time.monotonic() + 20
        while len(fertig) < 2 and time.monotonic() < ende:
            qapp.processEvents()  # die Signale des Workers kommen ueber die Ereignisschleife an
            time.sleep(0.02)
    finally:
        w.stop()
        assert w.wait(10000)

    assert fehler == []
    assert [name for name, _ in fertig] == ["b.pdf", "a.pdf"]         # b zuerst, a danach doch noch
    assert [n for n, _ in _AnalyzerAttrappe.versuche] == ["a.pdf", "b.pdf", "a.pdf"]
    assert {frist for _, frist in _AnalyzerAttrappe.versuche} == {PDFAnalysisWorker.OCR_FRIST_S}
    assert fertig[0][1].ocr_ohne_seiten == (3, 4) and fertig[1][1].ocr_ohne_seiten == ()
    assert fertig[1][1].extracted_text == "Text a.pdf"


def test_zeitgrenze_reicht_fuer_langsame_rechner():
    """CEO im Issue: 60 Sekunden sind zu wenig."""
    assert PDFAnalysisWorker.OCR_FRIST_S >= 120


# --- Detailbereich ----------------------------------------------------------------

@pytest.fixture
def panel(qtbot, tmp_path, monkeypatch):
    from src.core.pdf_metadata import PDFMetadata
    from src.gui import detail_panel as dp
    from src.utils import config as cfg_mod
    from src.utils import database as db_mod
    from tests.conftest import patch_singletons

    cfg = cfg_mod.Config(config_path=tmp_path / "config.json")
    patch_singletons(monkeypatch, {
        "get_config": lambda: cfg,
        "get_database": lambda: db_mod.Database(db_path=str(tmp_path / "p.db")),
    })
    monkeypatch.setattr("src.core.pdf_metadata.read_metadata", lambda p: PDFMetadata())
    p = dp.DetailPanel()
    qtbot.addWidget(p)
    return p


def test_detailbereich_nennt_fehlende_seiten(panel):
    label = panel.ocr_zeitgrenze_label
    assert label.isHidden()
    panel.ocr_zeitgrenze_zeigen((3, 4, 5))
    assert not label.isHidden()
    assert label.text() == "Texterkennung dauerte zu lange, Vorschläge ohne Seiten 3 bis 5"
    panel.ocr_zeitgrenze_zeigen([2])
    assert label.text() == "Texterkennung dauerte zu lange, Vorschläge ohne Seite 2"
    panel.ocr_zeitgrenze_zeigen([5, 1, 3])
    assert label.text() == "Texterkennung dauerte zu lange, Vorschläge ohne Seiten 1, 3, 5"
    panel.ocr_zeitgrenze_zeigen(())
    assert label.isHidden()
    panel.ocr_zeitgrenze_zeigen([2])
    panel.clear()
    assert label.isHidden()


def test_ergebnis_ohne_zeitgrenze_hat_keine_fehlenden_seiten(tmp_path):
    assert PDFAnalysisResult(pdf_path=tmp_path / "a.pdf").ocr_ohne_seiten == ()


from tests.test_main_window_gui import fresh_singletons, main_window  # noqa: E402,F401


def test_hauptfenster_zeigt_hinweis_nur_bei_zeitgrenze(main_window, fresh_singletons):  # noqa: F811
    scan = fresh_singletons["tmp_path"] / "Scan"
    scan.mkdir(parents=True, exist_ok=True)
    a = scan / "a.pdf"
    a.write_bytes(b"%PDF-1.4\n%%EOF\n")
    label = main_window.detail_panel.ocr_zeitgrenze_label

    main_window._populate_detail_panel(a, PDFAnalysisResult(pdf_path=a, extracted_text="Text", ocr_ohne_seiten=(2, 3)))
    assert not label.isHidden() and label.text().endswith("ohne Seiten 2 bis 3")

    main_window._populate_detail_panel(a, PDFAnalysisResult(pdf_path=a, extracted_text="Text"))
    assert label.isHidden()
