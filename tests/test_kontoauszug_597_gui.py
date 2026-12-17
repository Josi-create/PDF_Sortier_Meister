"""Issue #597 an der Oberfläche: Schalter „Kontoauszüge so benennen“ wirkt überall, wo Namen entstehen.

Detail-Panel, Vorschläge aus dem Cache, Umbenennen-Dialog, Stapel (#218 und #579) und Einstellungen.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.test_kontoauszug_597 import GIRO, IBAN
from tests.test_stapel_umbenennen_579_gui import (  # noqa: F401 - Fixtures
    _in_den_cache,
    _namen,
    _starten,
    fresh_singletons,
    main_window,
    umgebung,
)

AUSZUG = "2026-11_Musterbank_Konto-3000"
KI_NAME = "2026-12-02_Bank_Kontoauszug.pdf"


def _auszug(win, pfad, konfidenz=0.9):
    _in_den_cache(win, pfad, KI_NAME, konfidenz)
    eintrag = win.pdf_cache._cache[pfad]
    eintrag.extracted_text = GIRO
    eintrag.llm_suggestions[0].metadata = {"korrespondent": "Musterbank", "subject": "Bank"}


@pytest.fixture
def schalter(fresh_singletons):
    return lambda an: fresh_singletons["config"].set("kontoauszug_namen", an)


def test_panel_mit_vorschlag_aus_dem_cache(umgebung, schalter):
    u = umgebung
    a, b = u.pfade[:2]
    _auszug(u.win, a)
    _in_den_cache(u.win, b, "Rechnung_Muster.pdf")
    panel = u.win.detail_panel
    schalter(False)  # Issue #638: neue Konfiguration ab Werk an - hier erst aus
    u.win.on_pdf_clicked(a)
    assert panel.name_input.text() == KI_NAME[:-4]

    schalter(True)
    panel.refresh_settings()  # wie nach dem Schliessen der Einstellungen
    assert panel.name_input.text() == AUSZUG
    assert "[Kontoauszug]" in panel.suggestions_list.item(0).text()
    panel._metadata_inputs["korrespondent"].setText("Neue Bank")  # der Name folgt dem Feld
    assert panel.name_input.text() == "2026-11_Neue-Bank_Konto-3000"
    u.win.on_pdf_clicked(b)
    assert panel.name_input.text() == "Rechnung_Muster"

    schalter(False)
    u.win.on_pdf_clicked(a)
    assert panel.name_input.text() == KI_NAME[:-4]
    assert u.win.pdf_cache.get_llm_suggestions(a)[0].filename == KI_NAME  # der Cache bleibt unberuehrt


def test_selbst_getippter_name_bleibt_beim_umschalten(umgebung, schalter):
    u = umgebung
    _auszug(u.win, u.pfade[0])
    u.win.on_pdf_clicked(u.pfade[0])
    panel = u.win.detail_panel
    panel.name_input.setText("Von Hand")
    panel._on_name_typed("Von Hand")
    schalter(True)
    panel.refresh_settings()
    assert panel.name_input.text() == "Von Hand"


def test_angeklickter_auszugsname_aendert_die_rangfolge_nicht(umgebung, schalter, fresh_singletons):
    u = umgebung
    _auszug(u.win, u.pfade[0])
    schalter(True)
    u.win.on_pdf_clicked(u.pfade[0])
    panel = u.win.detail_panel
    panel._on_suggestion_clicked(panel.suggestions_list.item(0))
    assert "kontoauszug" not in (fresh_singletons["config"].get("suggestion_kind_order") or [])


def test_frische_ki_antwort_verdraengt_den_auszugsnamen_nicht(umgebung, schalter):
    u = umgebung
    a = u.pfade[0]
    _auszug(u.win, a)
    schalter(True)
    u.win.on_pdf_clicked(a)
    neu = SimpleNamespace(filename="Ganz_anders.pdf", confidence=0.9, source="llm",
                          metadata={"korrespondent": "Musterbank"})
    u.win.detail_panel._on_llm_metadata_ready(a, [neu], "")
    assert u.win.detail_panel.name_input.text() == AUSZUG
    assert u.win.pdf_cache.get_llm_suggestions(a)[0].filename == "Ganz_anders.pdf"


@pytest.mark.parametrize("an", [False, True])
def test_stapel_umbenennen(umgebung, schalter, qtbot, an):
    u = umgebung
    a, b = u.pfade[:2]
    _auszug(u.win, a)
    _in_den_cache(u.win, b, "Rechnung_Muster.pdf")
    schalter(an)
    _starten(u, a, b)
    qtbot.waitUntil(lambda: bool(u.meldungen), timeout=5000)
    assert (f"{AUSZUG}.pdf" if an else KI_NAME) in _namen(u)
    assert "Rechnung_Muster.pdf" in _namen(u) and u.ki.gefragt == []


def test_stapel_umbenennen_auch_bei_unsicherer_ki_und_doppeltem_auszug(umgebung, schalter, qtbot):
    u = umgebung
    for p in u.pfade[:2]:
        _auszug(u.win, p, konfidenz=0.3)
    schalter(True)
    _starten(u, *u.pfade[:2])
    qtbot.waitUntil(lambda: bool(u.meldungen), timeout=5000)
    # zweimal derselbe Auszug: nichts wird ueberschrieben
    assert {f"{AUSZUG}.pdf", f"{AUSZUG} (1).pdf"} <= set(_namen(u))


def test_stapel_ablage_nimmt_denselben_namen(umgebung, schalter):
    u = umgebung
    a, b = u.pfade[:2]
    _auszug(u.win, a)
    _in_den_cache(u.win, b, "Rechnung_Muster.pdf")
    schalter(True)
    eintraege = u.win._stapel_eintraege([a, b], None, "")
    assert [e.namen.new_name for e in eintraege] == [f"{AUSZUG}.pdf", "Rechnung_Muster.pdf"]


def test_umbenennen_dialog(umgebung, schalter, monkeypatch):
    u = umgebung
    _auszug(u.win, u.pfade[0])
    schalter(True)
    gezeigt = []

    class Dialog:
        DialogCode = SimpleNamespace(Accepted=1)

        def __init__(self, suggestions, **_k):
            gezeigt.extend(suggestions)

        def exec(self):
            return 0

    monkeypatch.setattr("src.gui.main_window.RenameDialog", Dialog)
    u.win.on_pdf_rename(u.pfade[0])
    assert gezeigt[0].name == f"{AUSZUG}.pdf" and gezeigt[0].metadata["korrespondent"] == "Musterbank"
    assert gezeigt[1].name == KI_NAME


def test_einstellungen_laden_und_speichern(main_window, fresh_singletons, qtbot):
    from src.gui.settings_dialog import SettingsDialog
    config = fresh_singletons["config"]
    dialog = SettingsDialog(main_window)
    qtbot.addWidget(dialog)
    assert dialog.kontoauszug_check.isChecked()  # Issue #638: neue Konfiguration ab Werk an
    dialog.kontoauszug_check.setChecked(False)
    dialog._save_settings()
    assert config.get("kontoauszug_namen") is False
    dialog.kontoauszug_check.setChecked(True)
    dialog._save_settings()
    assert config.get("kontoauszug_namen") is True
    neu = SettingsDialog(main_window)
    qtbot.addWidget(neu)
    assert neu.kontoauszug_check.isChecked()
    knoepfe = {b.property("baustein") for b in neu.pattern_chip_buttons}
    assert {"monat", "konto"} <= knoepfe


def test_ki_name_mit_ganzer_iban_wird_gekuerzt(main_window, monkeypatch):
    hc = main_window.hybrid_classifier
    antwort = SimpleNamespace(
        success=True, filename_suggestion=f"2026-11_Musterbank_{IBAN}.pdf", filename_reason="",
        confidence=0.9, metadata={}, tokens_used=0, error_message="")
    monkeypatch.setattr(hc, "llm_provider", SimpleNamespace(suggest_filename=lambda **_k: antwort))
    monkeypatch.setattr(hc, "llm_enabled", True)
    namen = [s.filename for s in hc.suggest_filename("Text", "scan.pdf", use_llm=True) if s.source == "llm"]
    assert namen == ["2026-11_Musterbank_3000.pdf"]
