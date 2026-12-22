"""Einstellungen: Knopf „Ollama starten“ unter der Modellauswahl.

Laeuft Ollama nicht, ist aber installiert, startet der Knopf es (gleiche Logik wie im
Fenster „Hintergrund-Analyse“: ``ollama_launcher.ensure_running``, Windows und macOS).
Danach werden die Modelle von selbst abgerufen und der rote Hinweis verschwindet.

Kein Test startet ein echtes Ollama: ``ensure_running``, ``ollama_lage`` und die
Suche nach der App bzw. dem Programm sind ersetzt.
"""
from __future__ import annotations

import threading

import pytest
from PyQt6.QtWidgets import QMessageBox

from src.ml import ollama_launcher
from src.ml.ollama_launcher import ollama_lage as echte_lage
from tests.test_ollama_meldungen_356_gui import _dialog, _ollama_mit_modell, fresh_config  # noqa: F401


@pytest.fixture
def installiert(monkeypatch):
    monkeypatch.setattr(ollama_launcher, "find_ollama_app", lambda: r"C:\Ollama\ollama app.exe")
    monkeypatch.setattr(ollama_launcher, "find_ollama_executable", lambda: None)


@pytest.fixture
def nicht_installiert(monkeypatch):
    monkeypatch.setattr(ollama_launcher, "find_ollama_app", lambda: None)
    monkeypatch.setattr(ollama_launcher, "find_ollama_executable", lambda: None)


def test_knopf_erscheint_wenn_ollama_installiert_aber_aus(qtbot, fresh_config, installiert):  # noqa: F811
    _ollama_mit_modell(fresh_config, "gemma4:latest")
    d = _dialog(qtbot)
    assert not d.ollama_start_button.isHidden()
    assert d.ollama_start_button.isEnabled()
    assert "„Ollama starten“" in d.ollama_status_label.text()


def test_kein_knopf_wenn_ollama_nicht_installiert(qtbot, fresh_config, nicht_installiert):  # noqa: F811
    _ollama_mit_modell(fresh_config, "gemma4:latest")
    d = _dialog(qtbot)
    assert d.ollama_start_button.isHidden()
    status = d.ollama_status_label.text()
    assert "nicht gefunden" in status and "ollama.com" in status
    assert "macOS" in status and "Windows" in status


def test_kein_knopf_wenn_ollama_laeuft(qtbot, fresh_config, installiert, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ollama_launcher, "ollama_lage", lambda url: (True, ["gemma4:latest"]))
    _ollama_mit_modell(fresh_config, "gemma4:latest")
    d = _dialog(qtbot)
    assert d.ollama_start_button.isHidden()


def test_kein_knopf_bei_anderem_anbieter(qtbot, fresh_config, installiert):  # noqa: F811
    _ollama_mit_modell(fresh_config, "gemma4:latest")
    d = _dialog(qtbot)
    d.provider_combo.setCurrentIndex(d._index_for_provider("openrouter"))
    assert d.ollama_start_button.isHidden()


def test_start_aktualisiert_modelle_und_hinweis_verschwindet(qtbot, fresh_config, installiert, monkeypatch):  # noqa: F811
    _ollama_mit_modell(fresh_config, "gemma4:latest")
    d = _dialog(qtbot)
    lage = {"laeuft": False}
    monkeypatch.setattr(ollama_launcher, "ollama_lage",
                        lambda url: (True, ["gemma4:latest", "qwen3:8b"]) if lage["laeuft"] else (False, []))
    freigabe = threading.Event()
    urls = []

    def starten(url, max_wait=None):
        urls.append(url)
        freigabe.wait(5)
        lage["laeuft"] = True
        return True, "gestartet"

    monkeypatch.setattr(ollama_launcher, "ensure_running", starten)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: pytest.fail("keine Fehlermeldung erwartet"))
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: pytest.fail("keine Fehlermeldung erwartet"))
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: pytest.fail("kein Erfolgsfenster erwartet"))

    d.ollama_start_button.click()
    # Waehrend des Starts: Knopf gesperrt, Statuszeile sagt es, zweiter Klick startet nichts
    assert not d.ollama_start_button.isEnabled()
    assert "wird gestartet" in d.ollama_status_label.text()
    assert d._ollama_starten() is False
    freigabe.set()
    qtbot.waitUntil(lambda: d.ollama_start_button.isHidden(), timeout=3000)
    assert urls == ["http://localhost:11434"]
    status = d.ollama_status_label.text()
    assert "läuft nicht" not in status and "2 Modell(e) installiert" in status
    eintraege = [d.model_combo.itemText(i) for i in range(d.model_combo.count())]
    assert "qwen3:8b" in eintraege
    assert d.model_combo.currentText() == "gemma4:latest"
    assert fresh_config.get_cached_models("ollama") == ["gemma4:latest", "qwen3:8b"]


def test_fehlgeschlagener_start_meldet_und_laesst_knopf_stehen(qtbot, fresh_config, installiert, monkeypatch):  # noqa: F811
    _ollama_mit_modell(fresh_config, "gemma4:latest")
    d = _dialog(qtbot)
    monkeypatch.setattr(ollama_launcher, "ensure_running",
                        lambda url, max_wait=None: (False, "Ollama antwortet nach 30 Sekunden nicht."))
    meldungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, titel, text: meldungen.append(text))

    d.ollama_start_button.click()
    qtbot.waitUntil(lambda: bool(meldungen), timeout=3000)
    assert "30 Sekunden" in meldungen[0]
    assert not d.ollama_start_button.isHidden() and d.ollama_start_button.isEnabled()
    assert "Ollama läuft nicht" in d.ollama_status_label.text()


def test_erfolg_meldet_dem_hauptfenster(qtbot, fresh_config, installiert, monkeypatch):  # noqa: F811
    """Auch bei „Abbrechen“ prueft das Hauptfenster die Verbindung neu."""
    from PyQt6.QtWidgets import QWidget

    from src.gui.settings_dialog import SettingsDialog

    class _Haupt(QWidget):
        def __init__(self):
            super().__init__()
            self.ergebnisse = []

        def _on_ollama_start_ergebnis(self, ok, meldung):
            self.ergebnisse.append(ok)

    _ollama_mit_modell(fresh_config, "gemma4:latest")
    haupt = _Haupt()
    qtbot.addWidget(haupt)
    d = SettingsDialog(haupt)
    monkeypatch.setattr(ollama_launcher, "ensure_running", lambda url, max_wait=None: (True, "ok"))
    d.ollama_start_button.click()
    qtbot.waitUntil(lambda: haupt.ergebnisse == [True], timeout=3000)


def test_aktualisieren_unterscheidet_server_und_leere_liste(qtbot, fresh_config, installiert, monkeypatch):
    _ollama_mit_modell(fresh_config, "gemma4:latest")
    d = _dialog(qtbot)
    d.refresh_models_button.click()
    assert not d.ollama_start_button.isHidden()
    assert "ollama pull" not in d.ollama_status_label.text()
    d.base_url_input.setText("http://server.invalid:11434")
    assert d.ollama_start_button.isHidden()
    d.refresh_models_button.click()
    assert d.ollama_start_button.isHidden() and not d._ollama_starten()
    assert "Server-URL" in d.ollama_status_label.text()
    assert "ollama pull" not in d.ollama_status_label.text()
    monkeypatch.setattr(ollama_launcher, "ollama_lage", lambda url: (True, []))
    d.refresh_models_button.click()
    assert "ollama pull" in d.ollama_status_label.text()
    assert d.ollama_start_button.isHidden()


def test_aktualisieren_ohne_installation(qtbot, fresh_config, nicht_installiert):
    _ollama_mit_modell(fresh_config, "gemma4:latest")
    d = _dialog(qtbot)
    d.refresh_models_button.click()
    assert "ollama.com" in d.ollama_status_label.text()
    assert "ollama pull" not in d.ollama_status_label.text()
    assert d.ollama_start_button.isHidden()


@pytest.mark.parametrize("antwort,erwartet", [
    (b'{"models":[]}', (True, [])),
    (b'{"models":[{"name":"test"}]}', (True, ["test"])),
    (b'{"error":"offline"}', (False, [])),
    (b'not json', (False, [])),
])
def test_modellliste_fehler_ist_keine_leere_liste(monkeypatch, antwort, erwartet):
    from io import BytesIO

    monkeypatch.setattr("urllib.request.urlopen", lambda url, timeout: BytesIO(antwort))
    assert echte_lage("http://server.invalid") == erwartet
