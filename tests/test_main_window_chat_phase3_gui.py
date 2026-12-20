"""MainWindow (Phase 3, Issue #166/#167; seit #548 eigener Hauptreiter „Chat“): Bezug beim Reiterwechsel,
"Nach … verschieben" aus dem Chat, belegter Ordner als Vorschlag.

Fixtures stammen aus tests/test_auto_next_after_move_gui.py (tmp-Config, bestaetigte Verschiebe-Dialoge).
"""
from __future__ import annotations

from pathlib import Path

from src.ml.classifier import Suggestion
from tests.test_auto_next_after_move_gui import (  # noqa: F401 - Fixtures werden importiert
    _make_scan_folder,
    _prime_cache,
    fresh_singletons,
    main_window,
)


def _ziel(main_window, tmp_path: Path, name: str = "Energie") -> Path:
    ablage = tmp_path / "Ablage"
    ziel = ablage / name
    ziel.mkdir(parents=True)
    main_window.folder_manager.add_folder(ablage)
    return ziel


def test_chat_ist_eigener_hauptreiter_mit_vorschau(main_window):
    """Issue #548: Reiter Sortieren | Suche | Chat; links nur noch PDFs und Korrespondenten."""
    tabs = main_window.center_tabs
    assert [tabs.tabText(i) for i in range(tabs.count())] == ["Sortieren", "Suche", "Chat"]
    assert tabs.widget(2) is main_window.chat_seite
    assert main_window.chat_seite.splitter.widget(0) is main_window.chat_view
    assert main_window.chat_seite.splitter.widget(1) is main_window.chat_seite.vorschau
    leiste = main_window.chat_view.angezeigt_leiste
    assert main_window.chat_seite.vorschau.layout().itemAt(0).widget() is leiste
    assert main_window.chat_view.layout().indexOf(leiste) == -1
    left = main_window.left_tabs
    assert [left.tabText(i) for i in range(left.count())] == ["PDFs", "Korrespondenten"]
    assert main_window.chat_view.kompakt is True
    assert main_window.chat_view.schnellfragen_toggle is not None
    assert len(main_window.chat_view.schnellfragen_btns) == 6


def test_wechsel_in_den_chat_setzt_den_bezug(main_window, fresh_singletons):
    scan = _make_scan_folder(fresh_singletons["tmp_path"], ["a.pdf", "b.pdf"])
    main_window._navigate_to_folder(scan)
    _prime_cache(main_window, [scan / "a.pdf", scan / "b.pdf"])
    main_window.on_pdf_clicked(scan / "a.pdf")

    main_window.show_chat_tab()
    assert main_window.center_tabs.currentWidget() is main_window.chat_seite
    assert main_window.chat_view.bezug == scan / "a.pdf"
    assert not main_window.chat_view.bezug_box.isHidden()
    assert main_window.chat_view.angezeigt == scan / "a.pdf"  # rechts die Bezugs-PDF (load_pdf ist gepatcht)

    main_window.center_tabs.setCurrentIndex(0)
    main_window.on_pdf_clicked(scan / "b.pdf")
    main_window.show_chat_tab()
    assert main_window.chat_view.bezug == scan / "b.pdf"


def test_strg_j_oeffnet_den_chat(main_window, fresh_singletons):
    """Issue #548: Strg+J (Menü Ansicht) wechselt von jedem Reiter in den Chat."""
    from PyQt6.QtGui import QKeySequence

    aktion = next(a for a in main_window.findChildren(type(main_window.undo_action))
                  if a.shortcut() == QKeySequence("Ctrl+J"))
    main_window.center_tabs.setCurrentWidget(main_window.search_view)
    aktion.trigger()
    assert main_window.center_tabs.currentWidget() is main_window.chat_seite


def test_wechsel_aus_der_suche_nimmt_den_markierten_treffer(main_window, fresh_singletons, monkeypatch):
    """Issue #548: Aus „Suche“ wird der markierte Treffer (eine PDF) zum Bezug; ohne Treffer bleibt er."""
    pdf = fresh_singletons["tmp_path"] / "Treffer Müller.pdf"
    pdf.write_bytes(b"%PDF-1.4\n%%EOF\n")

    class _Karte:
        dok = {"pfad": str(pdf)}

    main_window.center_tabs.setCurrentWidget(main_window.search_view)
    monkeypatch.setattr(main_window.search_view, "aktuelle_karte", lambda: _Karte())
    main_window.show_chat_tab()
    assert main_window.chat_view.bezug == pdf

    main_window.center_tabs.setCurrentWidget(main_window.search_view)
    monkeypatch.setattr(main_window.search_view, "aktuelle_karte", lambda: None)
    main_window.show_chat_tab()
    assert main_window.chat_view.bezug == pdf


def test_verschieben_aus_dem_chat(main_window, fresh_singletons):
    tmp_path = fresh_singletons["tmp_path"]
    scan = _make_scan_folder(tmp_path, ["a.pdf", "b.pdf"])
    ziel = _ziel(main_window, tmp_path)
    main_window._navigate_to_folder(scan)
    _prime_cache(main_window, [scan / "a.pdf", scan / "b.pdf"])
    main_window.on_pdf_clicked(scan / "a.pdf")
    main_window.show_chat_tab()
    assert main_window.chat_view.bezug == scan / "a.pdf"

    main_window.chat_view.verschieben_requested.emit(str(ziel), str(scan / "a.pdf"))

    assert (ziel / "a.pdf").exists() and not (scan / "a.pdf").exists()
    assert main_window.center_tabs.currentIndex() == 0  # zurueck zu „Sortieren“
    assert main_window.left_tabs.currentIndex() == 0  # mit den PDFs
    assert main_window.chat_view.bezug is None  # die Datei liegt nicht mehr im Scan-Ordner
    assert len(main_window.pdf_widgets) == 1


def test_verschieben_per_zielordner_loescht_den_bezug(main_window, fresh_singletons):
    """Auch ohne den Chat-Knopf (Klick auf Zielordner oder Vorschlag) ist der Bezug danach weg."""
    tmp_path = fresh_singletons["tmp_path"]
    scan = _make_scan_folder(tmp_path, ["a.pdf", "b.pdf"])
    ziel = _ziel(main_window, tmp_path)
    main_window._navigate_to_folder(scan)
    _prime_cache(main_window, [scan / "a.pdf", scan / "b.pdf"])
    main_window.on_pdf_clicked(scan / "a.pdf")
    main_window.show_chat_tab()
    assert main_window.chat_view.bezug == scan / "a.pdf"
    main_window.center_tabs.setCurrentIndex(0)

    main_window.move_pdf_to_folder_and_learn(scan / "a.pdf", ziel)  # wie ein Klick auf den Zielordner

    assert (ziel / "a.pdf").exists()
    assert main_window.chat_view.bezug is None

    # Eine andere PDF als Bezug bleibt unberuehrt, wenn nicht sie verschoben wird
    main_window.on_pdf_clicked(scan / "b.pdf")
    main_window.show_chat_tab()
    main_window.chat_view.set_bezug(scan / "b.pdf")
    (scan / "c.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    main_window._navigate_to_folder(scan)
    _prime_cache(main_window, [scan / "b.pdf", scan / "c.pdf"])
    main_window.show_chat_tab()
    main_window.chat_view.set_bezug(scan / "b.pdf")
    main_window.move_pdf_to_folder_and_learn(scan / "c.pdf", ziel)
    assert main_window.chat_view.bezug == scan / "b.pdf"


def test_verschieben_ohne_bezug_oder_mit_verschwundener_datei_tut_nichts(main_window, fresh_singletons):
    tmp_path = fresh_singletons["tmp_path"]
    scan = _make_scan_folder(tmp_path, ["a.pdf"])
    ziel = _ziel(main_window, tmp_path)
    main_window._navigate_to_folder(scan)
    main_window.chat_view.verschieben_requested.emit(str(ziel), "")  # kein Bezug
    assert (scan / "a.pdf").exists()
    main_window.chat_view.set_bezug(scan / "weg.pdf")
    main_window.chat_view.verschieben_requested.emit(str(ziel), str(scan / "weg.pdf"))  # Datei gibt es nicht
    assert not (ziel / "weg.pdf").exists()


def test_belegter_ordner_wird_vorschlag_im_detailbereich(main_window, fresh_singletons):
    tmp_path = fresh_singletons["tmp_path"]
    scan = _make_scan_folder(tmp_path, ["a.pdf"])
    ziel = _ziel(main_window, tmp_path)
    anderer = tmp_path / "Ablage" / "Telekom"
    anderer.mkdir()
    main_window._navigate_to_folder(scan)
    _prime_cache(main_window, [scan / "a.pdf"])
    main_window.on_pdf_clicked(scan / "a.pdf")
    main_window.display_suggestions([
        Suggestion(folder_path=anderer, folder_name="Telekom", confidence=0.4, reason="Ähnlicher Name",
                   relative_path="Ablage/Telekom"),
        Suggestion(folder_path=ziel, folder_name="Energie", confidence=0.31, reason="Historie",
                   relative_path="Ablage/Energie"),
    ])
    main_window.show_chat_tab()

    main_window.chat_view.ordner_belegt.emit(str(ziel), "belegt durch [2], [3]")

    erster = main_window._shown_suggestions[0]
    assert Path(erster.folder_path) == ziel
    assert erster.confidence == 0.9 and erster.reason == "Historie + Chat bestätigt"
    assert len(main_window._shown_suggestions) == 2

    # Ohne passenden Bezug (andere Datei ausgewaehlt) bleibt die Liste
    main_window.chat_view.set_bezug(scan / "andere.pdf")
    main_window.chat_view.ordner_belegt.emit(str(anderer), "belegt durch [4]")
    assert Path(main_window._shown_suggestions[0].folder_path) == ziel
