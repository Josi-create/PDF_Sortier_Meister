"""Tests fuer main._apply_wizard_result (Issue #65).

Nach dem Erststart-Wizard muss der LLM-Provider im Hauptfenster neu
initialisiert werden, sonst zeigt die Statusleiste "LLM: Aus", obwohl der
Wizard z.B. Ollama erfolgreich eingerichtet hat. Ursache: der
HybridClassifier des Hauptfensters wird VOR dem Wizard mit Provider "none"
gebaut und ohne einen expliziten Re-Init-Aufruf nie aktualisiert.

Nutzt ein Fake-Fenster (MagicMock) statt eines echten MainWindow, damit der
Test schnell und ohne Qt-Widget-Erzeugung laeuft. Da src.main beim Import
src.gui.main_window mitzieht, laeuft der Test trotzdem ueber die
qtbot-Fixture (pytest-qt), damit eine QApplication existiert.
"""
from __future__ import annotations

from unittest.mock import MagicMock

from src.main import _apply_wizard_result


def test_apply_wizard_result_reinits_llm_with_scan_folder(qtbot, fresh_config):
    """Wizard hat einen Scan-Ordner gesetzt: _start_laden() (laedt wie beim normalen Start, #543) UND
    _on_settings_changed() (re-init LLM-Provider, Status, Pre-Caching)
    muessen aufgerufen werden."""
    fresh_config.set_scan_folder("C:/irgendein/ordner")
    window = MagicMock()

    _apply_wizard_result(window, fresh_config)

    window._start_laden.assert_called_once()
    window._on_settings_changed.assert_called_once()


def test_apply_wizard_result_reinits_llm_without_scan_folder(qtbot, fresh_config):
    """Wizard wurde ohne Scan-Ordner beendet (z.B. abgebrochen):
    Laden ist sinnlos und wird uebersprungen, aber der
    LLM-Status muss trotzdem aktualisiert werden."""
    window = MagicMock()

    _apply_wizard_result(window, fresh_config)

    window._start_laden.assert_not_called()
    window._on_settings_changed.assert_called_once()


def test_apply_wizard_result_calls_settings_changed_after_initial_load(qtbot, fresh_config):
    """Reihenfolge ist wichtig: _start_laden() zuerst (laedt die PDFs),
    danach _on_settings_changed() (re-init LLM + Pre-Caching), damit das
    Pre-Caching die bereits geladenen PDFs sieht."""
    fresh_config.set_scan_folder("C:/irgendein/ordner")
    calls = []
    window = MagicMock()
    window._start_laden.side_effect = lambda: calls.append("start_laden")
    window._on_settings_changed.side_effect = lambda: calls.append("settings_changed")

    _apply_wizard_result(window, fresh_config)

    assert calls == ["start_laden", "settings_changed"]


def test_schedule_startup_hints_shows_first_steps_before_backup(qtbot):
    """Erststart-Reihenfolge: Erste Schritte vor dem Backup-Hinweis, und beide
    erst nach der Verzoegerung (also nach dem Einrichtungsassistenten, der
    vorher synchron per exec() lief)."""
    from src.main import _schedule_startup_hints

    calls = []
    window = MagicMock()
    window.show_first_steps_hint.side_effect = lambda: calls.append("first_steps")
    window.show_backup_hint.side_effect = lambda: calls.append("backup")

    _schedule_startup_hints(window, delay_ms=0)
    assert calls == []  # nichts synchron

    qtbot.waitUntil(lambda: len(calls) == 2, timeout=2000)
    assert calls == ["first_steps", "backup"]


def test_schedule_startup_hints_zeigt_hoechstens_ein_fenster(qtbot):
    """Live-Test-Wunsch: pro Start nur EIN Hinweisfenster - der erste faellige."""
    from src.main import _schedule_startup_hints

    calls = []
    window = MagicMock()
    window.show_first_steps_hint.side_effect = lambda: calls.append("first_steps") or False
    window.show_backup_hint.side_effect = lambda: calls.append("backup") or True
    window.check_backup_reminder.side_effect = lambda: calls.append("frage") or True
    window.show_support_hint.side_effect = lambda: calls.append("support") or True

    _schedule_startup_hints(window, delay_ms=0)
    qtbot.waitUntil(lambda: len(calls) >= 2, timeout=2000)
    qtbot.wait(50)
    assert calls == ["first_steps", "backup"]


def test_nach_dem_assistenten_erscheint_die_pdf(qtbot, fresh_config, tmp_path, monkeypatch):
    """Issue #543: Nach dem Assistenten steht die PDF im Scan-Ordner sofort da und ist ausgewaehlt.

    Echtes Hauptfenster; der Lade-Timer des Starts (100 ms) feuert, waehrend der
    Assistent noch offen ist und es keinen Scan-Ordner gibt - wie beim Erststart.
    """
    import fitz
    from PyQt6.QtCore import QSettings

    from src.gui import main_window as mw_mod
    from src.ml import classifier as cl_mod
    from src.ml import hybrid_classifier as hc_mod
    from src.core import pdf_cache as pc_mod
    from src.utils import database as db_mod
    from tests.conftest import patch_singletons

    fresh_config.set("persist_pdf_cache", False)
    monkeypatch.setattr(pc_mod.PDFCache, "_instance", None)
    patch_singletons(monkeypatch, {
        "get_config": lambda: fresh_config,
        "get_database": lambda: db_mod.Database(db_path=str(tmp_path / "h.db")),
        "get_classifier": cl_mod.PDFClassifier,
        "get_hybrid_classifier": hc_mod.HybridClassifier,
        "get_pdf_cache": pc_mod.PDFCache,
    })
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    monkeypatch.setattr(mw_mod.QMainWindow, "showMaximized", lambda self: None)
    monkeypatch.setattr(mw_mod.QMainWindow, "show", lambda self: None)
    win = mw_mod.MainWindow()
    try:
        qtbot.wait(300)  # Assistent offen: der Start-Timer findet keinen Scan-Ordner
        assert win.pdf_widgets == []

        scan = tmp_path / "Scans"
        scan.mkdir()
        doc = fitz.open()
        doc.new_page().insert_text((72, 72), "Rechnung")
        doc.save(scan / "scan_0042.pdf")
        doc.close()
        ziel = tmp_path / "PDF-Sammlung"
        ziel.mkdir()
        fresh_config.set_scan_folder(str(scan))
        fresh_config.add_target_folder(str(ziel))

        _apply_wizard_result(win, fresh_config)

        assert [w.pdf_path.name for w in win.pdf_widgets] == ["scan_0042.pdf"]
        assert win.empty_label.isHidden() and not win.pdf_scroll_area.isHidden()
        assert win.selected_pdf is not None and win.selected_pdf.name == "scan_0042.pdf"
    finally:
        win.close()
        from PyQt6 import sip
        sip.delete(win)
