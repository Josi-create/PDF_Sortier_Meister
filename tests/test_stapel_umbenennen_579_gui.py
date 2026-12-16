"""Issue #579: "Ausgewählte (n) auto-umbenennen (LLM)" nutzt vorhandene KI-Vorschläge und läuft im Hintergrund.

Die KI ist ein Ersatz im echten LLM-Worker des PDF-Caches: So ist mitgeprueft, dass die Anfragen
nicht im GUI-Thread und nie gleichzeitig laufen. Fixtures wie in test_auto_next_after_move_gui.py.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QMessageBox, QPushButton

from src.core.pdf_cache import LLMSuggestion, PDFAnalysisResult
from src.gui import stapel_umbenennen
from src.gui.stapel_umbenennen import gleicher_name
from tests.test_auto_next_after_move_gui import (  # noqa: F401 - Fixtures
    _make_scan_folder,
    fresh_singletons,
    main_window,
)

NAMEN = ["a.pdf", "b.pdf", "c.pdf", "d.pdf"]


class ErsatzKI:
    """Antwortet mit "KI_<alter Name>"; ``tor`` haelt die Antwort zurueck, ``fehler`` laesst sie scheitern."""

    def __init__(self):
        self.gefragt: list[str] = []
        self.threads: set[int] = set()
        self.gleichzeitig = self.hoechstens = 0
        self.tor = threading.Event()
        self.tor.set()
        self.fehler = ""

    def suggest_filename(self, current_filename, **_k):
        self.gefragt.append(current_filename)
        self.threads.add(threading.get_ident())
        self.gleichzeitig += 1
        self.hoechstens = max(self.hoechstens, self.gleichzeitig)
        self.tor.wait(20)
        self.gleichzeitig -= 1
        if self.fehler:
            raise RuntimeError(self.fehler)
        return [SimpleNamespace(filename=f"KI_{current_filename}", confidence=0.9, source="llm",
                                metadata={"korrespondent": "Muster GmbH"})]


def _in_den_cache(win, pfad: Path, ki_name: str = "", konfidenz: float = 0.9) -> None:
    win.pdf_cache._cache[pfad] = PDFAnalysisResult(
        pdf_path=pfad, extracted_text="Schreiben", keywords=["rechnung"],
        file_modified=pfad.stat().st_mtime,
        llm_suggestions=[LLMSuggestion(filename=ki_name, confidence=konfidenz, metadata={})] if ki_name else [],
        llm_fetched=bool(ki_name),
    )


@pytest.fixture
def umgebung(main_window, fresh_singletons, monkeypatch):
    scan = _make_scan_folder(fresh_singletons["tmp_path"], NAMEN)
    win = main_window
    win.pdf_cache.set_llm_precache_enabled(False)
    pfade = [scan / n for n in NAMEN]
    for p in pfade:
        _in_den_cache(win, p)
    win._navigate_to_folder(scan)
    ki = ErsatzKI()
    monkeypatch.setattr(win.hybrid_classifier, "is_llm_available", lambda: True)
    monkeypatch.setattr(win.hybrid_classifier, "suggest_filename", ki.suggest_filename)
    win.pdf_cache.start_llm_worker()
    win.pdf_cache._llm_worker._hybrid_classifier = win.hybrid_classifier
    monkeypatch.setattr(win, "_write_pdf_metadata", lambda *a, **k: None)
    meldungen: list[str] = []
    monkeypatch.setattr(stapel_umbenennen.QMessageBox, "information",
                        lambda *a, **k: meldungen.append(a[2]))
    yield SimpleNamespace(win=win, scan=scan, pfade=pfade, ki=ki, meldungen=meldungen)
    ki.tor.set()
    win.pdf_cache.stop_llm_worker()


def _starten(u, *pfade: Path) -> None:
    u.win.selected_pdfs = list(pfade or u.pfade)
    u.win.on_batch_rename()


def _namen(u) -> list[str]:
    return sorted(p.name for p in u.scan.iterdir())


def test_vorhandene_vorschlaege_ohne_neue_ki_anfrage(umgebung, qtbot):
    u = umgebung
    for p in u.pfade:
        _in_den_cache(u.win, p, f"Cache_{p.name}")
    _starten(u)
    qtbot.waitUntil(lambda: bool(u.meldungen), timeout=5000)
    assert _namen(u) == [f"Cache_{n}" for n in NAMEN]
    assert u.ki.gefragt == []
    assert "Umbenannt: 4" in u.meldungen[0]
    assert u.win._umbenennen_lauf is None
    # die Kacheln kennen die neuen Pfade, der Cache auch
    assert sorted(w.pdf_path.name for w in u.win.pdf_widgets) == _namen(u)
    assert u.win.pdf_cache.has_llm_suggestions(u.scan / "Cache_a.pdf")


def test_ki_laeuft_im_hintergrund_nacheinander_und_das_fenster_bleibt_bedienbar(umgebung, qtbot, caplog):
    u = umgebung
    _in_den_cache(u.win, u.pfade[3], "Cache_d.pdf")
    u.ki.tor.clear()
    with caplog.at_level(logging.INFO, logger="pdf_sortier_meister"):
        _starten(u)
        assert u.win._umbenennen_lauf is not None  # on_batch_rename wartet nicht
        assert u.win._umbenennen_lauf.fortschritt.windowModality() == Qt.WindowModality.NonModal
        # die Datei mit vorhandenem Vorschlag ist fertig, waehrend die KI noch an der ersten arbeitet
        qtbot.waitUntil(lambda: (u.scan / "Cache_d.pdf").exists() and u.ki.gefragt == ["a.pdf"], timeout=5000)
        assert u.win.selected_pdfs == []
        u.ki.tor.set()
        qtbot.waitUntil(lambda: bool(u.meldungen), timeout=10000)
    assert _namen(u) == ["Cache_d.pdf", "KI_a.pdf", "KI_b.pdf", "KI_c.pdf"]
    assert u.ki.gefragt == ["a.pdf", "b.pdf", "c.pdf"] and u.ki.hoechstens == 1
    assert threading.get_ident() not in u.ki.threads
    zeilen = [r.getMessage() for r in caplog.records if "Stapel-Umbenennen" in r.getMessage()]
    assert len([z for z in zeilen if " ms: " in z]) == 4  # je Datei eine Zeitzeile
    assert any("KI aus dem Cache" in z for z in zeilen) and any("| KI " in z for z in zeilen)
    assert not any(".pdf" in z for z in zeilen)


def test_abbrechen_wirkt_sofort_und_fragt_die_ki_nicht_weiter(umgebung, qtbot):
    u = umgebung
    u.ki.tor.clear()
    _starten(u)
    qtbot.waitUntil(lambda: u.ki.gefragt == ["a.pdf"], timeout=5000)
    u.win._umbenennen_lauf.fortschritt.findChild(QPushButton).click()
    assert u.win._umbenennen_lauf is None  # noch waehrend die KI arbeitet
    assert "abgebrochen" in u.meldungen[0] and "Nicht bearbeitet: 4" in u.meldungen[0]
    u.ki.tor.set()
    # die laufende Antwort wird noch aufgehoben, die wartende Anfrage ist zurueckgenommen
    qtbot.waitUntil(lambda: u.win.pdf_cache.has_llm_suggestions(u.pfade[0]), timeout=5000)
    qtbot.wait(300)
    assert u.ki.gefragt == ["a.pdf"]
    assert u.win.pdf_cache.llm_pending_count() == 0
    assert _namen(u) == NAMEN and len(u.meldungen) == 1


def test_zweiter_start_waehrend_des_laufs(umgebung, qtbot):
    u = umgebung
    u.ki.tor.clear()
    _starten(u)
    lauf = u.win._umbenennen_lauf
    _starten(u)
    assert u.win._umbenennen_lauf is lauf
    assert "läuft noch" in u.win.statusbar.currentMessage()
    lauf.verwerfen()


def test_inzwischen_geloeschte_und_verschobene_dateien(umgebung, qtbot, monkeypatch):
    u = umgebung
    monkeypatch.setattr(stapel_umbenennen, "EXISTENZ_S", 0.0)
    u.ki.tor.clear()
    _starten(u)
    qtbot.waitUntil(lambda: u.ki.gefragt == ["a.pdf"], timeout=5000)
    u.pfade[0].unlink()  # gerade bei der KI
    u.pfade[1].rename(u.scan / "anders.pdf")  # wartet als naechste
    u.pfade[2].unlink()  # noch gar nicht angefragt
    qtbot.waitUntil(lambda: u.win._umbenennen_lauf.uebersprungen == 3, timeout=5000)
    u.ki.tor.set()
    qtbot.waitUntil(lambda: bool(u.meldungen), timeout=10000)
    assert _namen(u) == ["KI_d.pdf", "anders.pdf"]
    assert "Übersprungen: 3" in u.meldungen[0] and "Fehler" not in u.meldungen[0]


def test_fehler_des_anbieters_beendet_den_lauf_mit_grund(umgebung, qtbot):
    u = umgebung
    _in_den_cache(u.win, u.pfade[3], "Cache_d.pdf")
    u.ki.fehler = "HTTP 401: invalid api key"
    _starten(u)
    qtbot.waitUntil(lambda: bool(u.meldungen), timeout=10000)
    # der vorhandene Vorschlag zaehlt trotzdem; nach zwei Fehlern keine weitere Anfrage des Laufs
    assert _namen(u) == ["Cache_d.pdf", "a.pdf", "b.pdf", "c.pdf"]
    text = u.meldungen[0]
    assert "Umbenannt: 1" in text and "Fehler: 2" in text and "Nicht bearbeitet: 1" in text
    assert len(text.splitlines()[-1]) > 20  # der Grund im Klartext


def test_fehler_einer_einzelnen_datei_haelt_den_rest_nicht_auf(umgebung, qtbot, monkeypatch):
    u = umgebung
    for p in u.pfade:
        _in_den_cache(u.win, p, f"Cache_{p.name}")
    echt = u.win.file_manager.rename_file

    def rename(pfad, name):
        if Path(pfad).name == "b.pdf":
            raise PermissionError("gesperrt")
        return echt(pfad, name)

    monkeypatch.setattr(u.win.file_manager, "rename_file", rename)
    _starten(u)
    qtbot.waitUntil(lambda: bool(u.meldungen), timeout=5000)
    assert _namen(u) == ["Cache_a.pdf", "Cache_c.pdf", "Cache_d.pdf", "b.pdf"]
    assert "Umbenannt: 3" in u.meldungen[0] and "Fehler: 1" in u.meldungen[0]


def test_offener_dialog_haelt_den_lauf_an(umgebung, qtbot, monkeypatch):
    u = umgebung
    for p in u.pfade:
        _in_den_cache(u.win, p, f"Cache_{p.name}")
    dialog = QDialog()
    qtbot.addWidget(dialog)
    monkeypatch.setattr(stapel_umbenennen.QApplication, "activeModalWidget", staticmethod(lambda: dialog))
    _starten(u)
    qtbot.wait(400)
    assert _namen(u) == NAMEN
    monkeypatch.setattr(stapel_umbenennen.QApplication, "activeModalWidget", staticmethod(lambda: None))
    qtbot.waitUntil(lambda: bool(u.meldungen), timeout=5000)
    assert _namen(u) == [f"Cache_{n}" for n in NAMEN]


def test_angezeigte_datei_zieht_im_detail_panel_mit(umgebung, qtbot):
    u = umgebung
    a = u.pfade[0]
    u.ki.tor.clear()
    _starten(u)
    qtbot.waitUntil(lambda: u.ki.gefragt == ["a.pdf"], timeout=5000)
    u.win.on_pdf_clicked(a)
    assert u.win.detail_panel.get_current_pdf() == a
    u.ki.tor.set()
    qtbot.waitUntil(lambda: bool(u.meldungen), timeout=10000)
    assert u.win.detail_panel.get_current_pdf() == u.scan / "KI_a.pdf"
    assert u.win.selected_pdf == u.scan / "KI_a.pdf"


def test_schliessen_waehrend_des_laufs(umgebung, qtbot):
    u = umgebung
    u.ki.tor.clear()
    _starten(u)
    qtbot.waitUntil(lambda: u.ki.gefragt == ["a.pdf"], timeout=5000)
    threading.Timer(0.2, u.ki.tor.set).start()
    u.win.close()
    assert u.win._umbenennen_lauf is None and u.meldungen == []
    assert _namen(u) == NAMEN


def test_geaenderte_datei_nimmt_nicht_den_alten_vorschlag(umgebung, qtbot):
    u = umgebung
    for p in u.pfade:
        _in_den_cache(u.win, p, f"Cache_{p.name}")
    u.win.pdf_cache._cache[u.pfade[0]].file_modified -= 100
    angefragt = []
    u.win.pdf_cache.vorziehen = lambda pfad, mit_ki, analysiert=None: (angefragt.append(pfad), analysiert(None))
    try:
        _starten(u)
        qtbot.waitUntil(lambda: bool(u.meldungen), timeout=5000)
    finally:
        del u.win.pdf_cache.vorziehen
    assert angefragt == [u.pfade[0]]
    assert "a.pdf" in _namen(u)


def test_nach_dem_metadaten_schreiben_gilt_der_cache_weiter(umgebung, qtbot, monkeypatch):
    """Das Schreiben aendert die Datei; der Vorschlag darf dadurch nicht verfallen (sonst fragt der Vorabruf neu)."""
    u = umgebung
    _in_den_cache(u.win, u.pfade[0], "Neu.pdf")
    _in_den_cache(u.win, u.pfade[1], "Unsicher.pdf", konfidenz=0.4)

    def schreiben(pfad, *_a):
        import os
        os.utime(pfad, (1_700_000_000, 1_700_000_000))

    monkeypatch.setattr(u.win, "_write_pdf_metadata", schreiben)
    _starten(u, *u.pfade[:2])
    qtbot.waitUntil(lambda: bool(u.meldungen), timeout=5000)
    assert u.win.pdf_cache.get(u.scan / "Neu.pdf") is not None
    assert "Übersprungen: 1" in u.meldungen[0] and (u.scan / "b.pdf").exists()


def test_gleicher_name_kennt_den_zaehler():
    assert gleicher_name("2026_Rechnung.pdf", "2026_Rechnung.pdf")
    assert gleicher_name("2026_Rechnung (2).PDF", "2026_Rechnung.pdf")
    assert not gleicher_name("scan (1).pdf", "2026_Rechnung.pdf")


def test_frage_verneint_startet_nichts(umgebung, monkeypatch):
    u = umgebung
    monkeypatch.setattr(stapel_umbenennen.QMessageBox, "question",
                        lambda *a, **k: QMessageBox.StandardButton.No)
    _starten(u)
    assert u.win._umbenennen_lauf is None and u.win.selected_pdfs == u.pfade
