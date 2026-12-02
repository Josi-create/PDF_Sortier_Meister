"""Issue #335 (GUI): Menueeintrag "PDF bearbeiten (LibreOffice)…", Hinweise, Uebernahme ueber das Hauptfenster.

LibreOffice wird in keinem Test gestartet und keine Web-Seite geoeffnet: ``starten``,
``finde_libreoffice`` und ``adresse_oeffnen`` sind ersetzt.
"""
from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest
from PyQt6.QtWidgets import QMessageBox

from src.core import pdf_extern as pe
from src.core.pdf_metadata import PDFMetadata, read_metadata, write_metadata
from src.gui import pdf_extern as pg
from src.gui import seiten_bearbeiten as sb
from src.gui.pdf_thumbnail import PDFThumbnailWidget
from tests.test_stack_pdfs_gui import fresh_singletons, main_window, no_background_threads  # noqa: F401 - Fixtures


def _pdf(pfad: Path, text: str = "Rechnung Nr. 4711") -> Path:
    doc = pymupdf.open()
    try:
        doc.new_page().insert_text((72, 100), text, fontsize=14)
        doc.save(str(pfad))
    finally:
        doc.close()
    return pfad


def _text(pfad: Path) -> str:
    with pymupdf.open(str(pfad)) as doc:
        return " ".join(doc[0].get_text().split())


def test_kontextmenue_hat_pdf_bearbeiten(qtbot, tmp_path, fresh_config):
    pfad = _pdf(tmp_path / "a.pdf")
    kachel = PDFThumbnailWidget(pfad)
    qtbot.addWidget(kachel)
    aktion = next(a for a in kachel._build_context_menu().actions() if a.text() == "PDF bearbeiten (LibreOffice)…")

    with qtbot.waitSignal(kachel.extern_requested, timeout=1000) as signal:
        aktion.trigger()
    assert signal.args == [pfad]


@pytest.fixture
def lo(main_window, fresh_singletons, monkeypatch):  # noqa: F811
    """Scan-Ordner, LibreOffice "installiert", Start nur aufgezeichnet, Hinweis schon abgehakt."""
    tmp = fresh_singletons["tmp_path"]
    scan = tmp / "Scan"
    scan.mkdir()
    gestartet = []
    monkeypatch.setattr(pg, "finde_libreoffice", lambda: "soffice-test")
    monkeypatch.setattr(pe, "starten", lambda soffice, datei: gestartet.append((soffice, Path(datei))))
    monkeypatch.setattr(pe, "arbeitsordner", lambda: tmp / "pdf_bearbeiten")
    monkeypatch.setattr(sb, "sicherungs_ordner", lambda: tmp / "seiten_sicherung")
    monkeypatch.setattr(pg, "adresse_oeffnen", lambda url: pytest.fail("kein Browser im Test"))
    monkeypatch.setattr(pg.QMessageBox, "exec", lambda self: pytest.fail(f"unerwartetes Fenster: {self.text()}"))
    main_window.config.set(pg.HINWEIS_SCHLUESSEL, True)
    return type("LO", (), {"scan": scan, "gestartet": gestartet, "tmp": tmp})


def _exportieren(kopie: Path, text: str) -> None:
    """Was "Exportieren als PDF" tut: die Arbeitskopie durch eine neue Datei ersetzen."""
    neu = _pdf(kopie.with_name("export.tmp.pdf"), text)
    neu.replace(kopie)


def test_bearbeiten_startet_libreoffice_mit_einer_arbeitskopie(main_window, lo):  # noqa: F811
    pfad = _pdf(lo.scan / "Mäppchen.pdf")
    main_window._navigate_to_folder(lo.scan)
    vorher = pfad.read_bytes()

    main_window.on_pdf_extern(pfad)

    kopie = lo.tmp / "pdf_bearbeiten" / "Mäppchen.pdf"
    assert lo.gestartet == [("soffice-test", kopie)]
    assert kopie.read_bytes() == vorher and pfad.read_bytes() == vorher
    assert main_window._pdf_extern_timer.isActive()
    assert "LibreOffice" in main_window.statusbar.currentMessage()
    assert main_window._undo_stack == []


def test_export_wird_erst_nach_einem_ruhigen_takt_uebernommen_und_strg_z_holt_zurueck(main_window, lo, monkeypatch):  # noqa: F811
    pfad = _pdf(lo.scan / "Mäppchen.pdf")
    assert write_metadata(pfad, PDFMetadata(korrespondent="Stadtwerke Musterstadt", steuerjahr="2025", betrag="142.50"))
    main_window._navigate_to_folder(lo.scan)
    vorher = pfad.read_bytes()
    gemeldet = []
    monkeypatch.setattr(main_window, "_pdf_inhalt_geaendert", gemeldet.append)
    main_window.on_pdf_extern(pfad)
    kopie = lo.gestartet[0][1]

    pg.nachsehen(main_window)  # nichts geaendert
    assert pfad.read_bytes() == vorher
    _exportieren(kopie, "Rechnung geschwaerzt")
    pg.nachsehen(main_window)  # eben geaendert: abwarten, LibreOffice schreibt vielleicht noch
    assert pfad.read_bytes() == vorher and gemeldet == []

    pg.nachsehen(main_window)

    assert _text(pfad) == "Rechnung geschwaerzt"
    angaben = read_metadata(pfad)
    assert (angaben.korrespondent, angaben.steuerjahr, angaben.betrag) == ("Stadtwerke Musterstadt", "2025", "142.50")
    assert gemeldet == [pfad]
    eintrag = main_window._undo_stack[-1]
    assert eintrag["type"] == "seiten" and Path(eintrag["sicherung"]).read_bytes() == vorher
    assert "in LibreOffice bearbeitet" in main_window.statusbar.currentMessage()

    pg.nachsehen(main_window)  # derselbe Stand wird kein zweites Mal uebernommen
    assert len(main_window._undo_stack) == 1

    _exportieren(kopie, "zweite Fassung")  # der Anwender exportiert noch einmal
    pg.nachsehen(main_window)
    pg.nachsehen(main_window)
    assert _text(pfad) == "zweite Fassung"
    assert read_metadata(pfad).korrespondent == "Stadtwerke Musterstadt"
    assert len(main_window._undo_stack) == 2

    main_window.undo_last_action()
    assert _text(pfad) == "Rechnung geschwaerzt"
    main_window.undo_last_action()
    assert pfad.read_bytes() == vorher


def test_halb_geschriebener_export_wartet_weiter(main_window, lo, monkeypatch):  # noqa: F811
    pfad = _pdf(lo.scan / "a.pdf")
    main_window._navigate_to_folder(lo.scan)
    vorher = pfad.read_bytes()
    monkeypatch.setattr(main_window, "_pdf_inhalt_geaendert", lambda p: None)
    main_window.on_pdf_extern(pfad)
    kopie = lo.gestartet[0][1]

    kopie.write_bytes(b"%PDF-1.7\nhalb")
    for _ in range(3):
        pg.nachsehen(main_window)
    assert pfad.read_bytes() == vorher and main_window._undo_stack == []

    _exportieren(kopie, "fertig")
    pg.nachsehen(main_window)
    pg.nachsehen(main_window)
    assert _text(pfad) == "fertig"


def test_original_inzwischen_verschoben_aendert_nichts_und_nennt_die_arbeitskopie(main_window, lo):  # noqa: F811
    pfad = _pdf(lo.scan / "a.pdf")
    main_window._navigate_to_folder(lo.scan)
    main_window.on_pdf_extern(pfad)
    kopie = lo.gestartet[0][1]
    pfad.unlink()

    _exportieren(kopie, "neu")
    pg.nachsehen(main_window)
    pg.nachsehen(main_window)

    assert not pfad.exists() and main_window._undo_stack == []
    assert str(kopie) in main_window.statusbar.currentMessage()
    assert main_window._pdf_extern_sitzungen == []


def test_zweites_bearbeiten_derselben_pdf_frischt_die_arbeitskopie_auf(main_window, lo, monkeypatch):  # noqa: F811
    pfad = _pdf(lo.scan / "a.pdf", "erster Stand")
    main_window._navigate_to_folder(lo.scan)
    monkeypatch.setattr(main_window, "_pdf_inhalt_geaendert", lambda p: None)
    main_window.on_pdf_extern(pfad)
    _pdf(pfad, "im Programm gedreht")  # die PDF aendert sich inzwischen im Programm

    main_window.on_pdf_extern(pfad)

    kopie = lo.gestartet[1][1]
    assert kopie == lo.gestartet[0][1] and len(main_window._pdf_extern_sitzungen) == 1
    assert _text(kopie) == "im Programm gedreht"
    pg.nachsehen(main_window)
    pg.nachsehen(main_window)  # das Auffrischen selbst ist keine Aenderung aus LibreOffice
    assert main_window._undo_stack == []


def test_zwei_pdfs_gleichen_namens_bekommen_eigene_arbeitskopien(main_window, lo):  # noqa: F811
    anderer = lo.tmp / "Ablage"
    anderer.mkdir()
    a, b = _pdf(lo.scan / "a.pdf", "aus Scan"), _pdf(anderer / "a.pdf", "aus Ablage")
    main_window._navigate_to_folder(lo.scan)

    main_window.on_pdf_extern(a)
    main_window.on_pdf_extern(b)

    kopien = [k for _, k in lo.gestartet]
    assert [k.name for k in kopien] == ["a.pdf", "a (2).pdf"]
    assert [_text(k) for k in kopien] == ["aus Scan", "aus Ablage"]


def test_ohne_libreoffice_kommt_der_hinweis_mit_download_seite(main_window, lo, monkeypatch):  # noqa: F811
    pfad = _pdf(lo.scan / "a.pdf")
    main_window._navigate_to_folder(lo.scan)
    monkeypatch.setattr(pg, "finde_libreoffice", lambda: None)
    monkeypatch.setattr(pe, "current_language", lambda: "de")
    fenster, geoeffnet = [], []

    def _exec(box):
        fenster.append(box.text() + "\n" + box.informativeText())
        knopf = next(b for b in box.buttons() if b.text() == "Download-Seite öffnen")
        monkeypatch.setattr(box, "clickedButton", lambda: knopf)
        return 0

    monkeypatch.setattr(pg.QMessageBox, "exec", _exec)
    monkeypatch.setattr(pg, "adresse_oeffnen", lambda url: geoeffnet.append(url) or True)

    main_window.on_pdf_extern(pfad)

    assert len(fenster) == 1 and "LibreOffice" in fenster[0] and pe.DOWNLOAD_URL_DE in fenster[0]
    assert geoeffnet == [pe.DOWNLOAD_URL_DE]
    assert lo.gestartet == [] and not (lo.tmp / "pdf_bearbeiten").exists()


def test_hinweis_erklaert_den_ablauf_und_laesst_sich_abhaken(main_window, lo, monkeypatch):  # noqa: F811
    pfad = _pdf(lo.scan / "a.pdf")
    main_window._navigate_to_folder(lo.scan)
    main_window.config.set(pg.HINWEIS_SCHLUESSEL, False)
    fenster = []
    antwort = {"knopf": QMessageBox.StandardButton.Cancel, "abhaken": True}

    def _exec(box):
        fenster.append(box.text() + "\n" + box.informativeText())
        box.checkBox().setChecked(antwort["abhaken"])
        return antwort["knopf"]

    monkeypatch.setattr(pg.QMessageBox, "exec", _exec)

    main_window.on_pdf_extern(pfad)  # Abbrechen: nichts startet, das Haekchen zaehlt nicht
    assert lo.gestartet == [] and not main_window.config.get(pg.HINWEIS_SCHLUESSEL)
    assert "a.pdf" in fenster[0] and "Exportieren als PDF" in fenster[0] and "Gescannte Seiten" in fenster[0]

    antwort.update(knopf=QMessageBox.StandardButton.Ok, abhaken=False)
    main_window.on_pdf_extern(pfad)  # OK ohne Haekchen: startet, Hinweis kommt wieder
    main_window.on_pdf_extern(pfad)
    assert len(lo.gestartet) == 2 and len(fenster) == 3

    antwort.update(abhaken=True)
    main_window.on_pdf_extern(pfad)
    main_window.on_pdf_extern(pfad)  # abgehakt: kein Fenster mehr
    assert len(lo.gestartet) == 4 and len(fenster) == 4
    assert main_window.config.get(pg.HINWEIS_SCHLUESSEL) is True


def test_start_scheitert_meldet_es(main_window, lo, monkeypatch):  # noqa: F811
    pfad = _pdf(lo.scan / "a.pdf")
    main_window._navigate_to_folder(lo.scan)
    meldungen = []

    def _kaputt(soffice, datei):
        raise OSError("soffice fehlt")

    monkeypatch.setattr(pe, "starten", _kaputt)
    monkeypatch.setattr(pg.QMessageBox, "critical", lambda parent, titel, text: meldungen.append(text))

    main_window.on_pdf_extern(pfad)

    assert len(meldungen) == 1 and "soffice fehlt" in meldungen[0]
