"""Issue #596: Hinweis, wenn die lokale KI ohne Grafikkarte rechnet.

Die Grafikkarten-Erkennung wird nachgebildet; es wird kein Modell geladen.
"""
from __future__ import annotations

import types

import pytest

from src.utils.hardware import GpuInfo, dauer_ohne_grafikkarte, hat_passende_grafikkarte


# --- Erkennung -------------------------------------------------------------------

@pytest.mark.parametrize("gpus, erwartet", [
    ([], False),
    ([GpuInfo("Intel(R) UHD Graphics 620", 0, False, "intel")], False),
    ([GpuInfo("NVIDIA GeForce GT 1030", 2048, True, "nvidia")], False),   # zu klein
    ([GpuInfo("Intel(R) Arc(TM) A770", 16384, True, "intel")], False),    # Ollama nutzt sie nicht
    ([GpuInfo("NVIDIA GeForce RTX 3060", 12288, True, "nvidia")], True),
    ([GpuInfo("Intel(R) UHD Graphics", 0, False, "intel"),
      GpuInfo("AMD Radeon RX 7600", 8192, True, "amd")], True),
])
def test_passende_grafikkarte(gpus, erwartet):
    assert hat_passende_grafikkarte(gpus, apple=False) is erwartet


def test_apple_silicon_gilt_als_passend():
    assert hat_passende_grafikkarte([], apple=True) is True


def test_dauer_waechst_mit_der_anzahl():
    assert dauer_ohne_grafikkarte(1) == (1, 2)
    assert dauer_ohne_grafikkarte(12) == (4, 24)
    assert dauer_ohne_grafikkarte(0) == (1, 2)


def _hc(name="Ollama", url="http://localhost:11434"):
    provider = types.SimpleNamespace(_get_base_url=lambda: url)
    return types.SimpleNamespace(
        get_llm_provider_name=lambda: name, llm_provider=provider,
        is_llm_available=lambda: True,
    )


@pytest.mark.parametrize("name, url, ohne_karte, erwartet", [
    ("Ollama", "http://localhost:11434", True, True),
    ("Ollama", "http://127.0.0.1:11434", False, False),    # Grafikkarte da
    ("Ollama Cloud", "https://ollama.com", True, False),
    ("Claude", "", True, False),
    ("Ollama", "http://server-im-keller:11434", True, False),  # rechnet woanders
])
def test_rechnet_lokal_ohne_grafikkarte(name, url, ohne_karte, erwartet):
    from src.gui.hinweis_ohne_grafikkarte import rechnet_lokal_ohne_grafikkarte

    assert rechnet_lokal_ohne_grafikkarte(_hc(name, url), lambda: ohne_karte) is erwartet


# --- Band ------------------------------------------------------------------------

def test_band_nennt_dauer_und_knoepfe(qtbot):
    from src.gui.hinweis_ohne_grafikkarte import HinweisOhneGrafikkarte

    band = HinweisOhneGrafikkarte()
    qtbot.addWidget(band)
    assert band.isHidden()
    band.zeigen(12)
    assert not band.isHidden()
    assert "12 Dokumente" in band.text_label.text()
    assert "4 bis 24 Minuten" in band.text_label.text()
    assert band.anbieter_btn.text() == "Ollama Cloud oder anderen Anbieter wählen"

    with qtbot.waitSignal(band.anbieter_waehlen):
        band.anbieter_btn.click()
    assert band.isHidden()

    band.zeigen(3)
    with qtbot.waitSignal(band.ausgeblendet):
        band.ausblenden_btn.click()
    assert band.isHidden()


# --- Hauptfenster: einmal je Sitzung, dauerhaft ausblendbar ------------------------

class _Config(dict):
    def get(self, key, default=None):  # noqa: D401 - wie Config.get
        return super().get(key, default)

    def set(self, key, value, auto_save=True):
        self[key] = value


def _fenster(qtbot, monkeypatch, ohne_karte=True, config=None):
    from src.gui import hinweis_ohne_grafikkarte as modul
    from src.gui.main_window import MainWindow

    monkeypatch.setattr(modul, "rechnet_lokal_ohne_grafikkarte", lambda hc: ohne_karte)
    band = modul.HinweisOhneGrafikkarte()
    qtbot.addWidget(band)
    win = types.SimpleNamespace(
        hybrid_classifier=_hc(), config=config if config is not None else _Config(),
        hinweis_ohne_grafikkarte=band, _hinweis_ohne_grafikkarte_geprueft=False,
    )
    for name in ("_hinweis_ohne_grafikkarte_pruefen", "_hinweis_ohne_grafikkarte_aus"):
        setattr(win, name, types.MethodType(getattr(MainWindow, name), win))
    band.ausgeblendet.connect(lambda: win._hinweis_ohne_grafikkarte_aus())
    return win, band


def test_hauptfenster_zeigt_hinweis_beim_ersten_analysieren(qtbot, monkeypatch):
    win, band = _fenster(qtbot, monkeypatch)
    win._hinweis_ohne_grafikkarte_pruefen(0)
    assert band.isHidden()  # nichts zu analysieren
    win._hinweis_ohne_grafikkarte_pruefen(12)
    assert not band.isHidden()
    band.hide()
    win._hinweis_ohne_grafikkarte_pruefen(5)
    assert band.isHidden()  # nur einmal je Sitzung


def test_hauptfenster_ohne_hinweis_mit_grafikkarte(qtbot, monkeypatch):
    win, band = _fenster(qtbot, monkeypatch, ohne_karte=False)
    win._hinweis_ohne_grafikkarte_pruefen(12)
    assert band.isHidden()


def test_ausblenden_gilt_dauerhaft(qtbot, monkeypatch):
    from src.gui.hinweis_ohne_grafikkarte import KONFIG_AUS

    config = _Config()
    win, band = _fenster(qtbot, monkeypatch, config=config)
    win._hinweis_ohne_grafikkarte_pruefen(12)
    band.ausblenden_btn.click()
    assert config[KONFIG_AUS] is True

    # naechste Sitzung
    win2, band2 = _fenster(qtbot, monkeypatch, config=config)
    win2._hinweis_ohne_grafikkarte_pruefen(12)
    assert band2.isHidden()
