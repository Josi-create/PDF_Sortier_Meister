"""Einstellungen: zuletzt gewaehltes Modell je Anbieter.

Wechselt man den Anbieter (z. B. OpenRouter -> Ollama -> OpenRouter), steht beim
Zurueckwechseln wieder das Modell, das man dort zuletzt hatte - auch nach dem Speichern
und erneuten Oeffnen der Einstellungen.
"""
from __future__ import annotations

from tests.test_ollama_meldungen_356_gui import _dialog, fresh_config  # noqa: F401


def _openrouter_mit_modell(config, modell):
    llm = config.get_llm_config()
    llm.update({"provider": "openrouter", "model": modell, "api_keys": {"openrouter": "sk-test"}})
    config.set("llm", llm)


def _waehle(d, provider):
    d.provider_combo.setCurrentIndex(d._index_for_provider(provider))


def test_zurueckwechseln_stellt_modell_wieder_ein(qtbot, fresh_config):  # noqa: F811
    _openrouter_mit_modell(fresh_config, "aion-labs/aion-2.0")
    d = _dialog(qtbot)
    assert d.model_combo.currentText() == "aion-labs/aion-2.0"
    _waehle(d, "ollama")
    assert d.model_combo.currentText() != "aion-labs/aion-2.0"
    _waehle(d, "openrouter")
    assert d.model_combo.currentText() == "aion-labs/aion-2.0"


def test_neu_gewaehltes_modell_wird_je_anbieter_gemerkt(qtbot, fresh_config):  # noqa: F811
    _openrouter_mit_modell(fresh_config, "aion-labs/aion-2.0")
    d = _dialog(qtbot)
    d.model_combo.setCurrentText("qwen/qwen3-32b")
    _waehle(d, "ollama")
    d.model_combo.setCurrentText("gpt-oss:20b")
    _waehle(d, "openrouter")
    assert d.model_combo.currentText() == "qwen/qwen3-32b"
    _waehle(d, "ollama")
    assert d.model_combo.currentText().split(" ")[0] == "gpt-oss:20b"


def test_gemerkte_modelle_ueberleben_speichern_und_neu_oeffnen(qtbot, fresh_config):  # noqa: F811
    _openrouter_mit_modell(fresh_config, "aion-labs/aion-2.0")
    d = _dialog(qtbot)
    _waehle(d, "ollama")
    d.model_combo.setCurrentText("gpt-oss:20b")
    d._apply_settings()
    llm = fresh_config.get_llm_config()
    assert llm["provider"] == "ollama" and llm["model"] == "gpt-oss:20b"
    assert llm["models"] == {"openrouter": "aion-labs/aion-2.0", "ollama": "gpt-oss:20b"}

    d2 = _dialog(qtbot)
    _waehle(d2, "openrouter")
    assert d2.model_combo.currentText() == "aion-labs/aion-2.0"


def test_genauer_name_vor_teilstueck(qtbot, fresh_config):  # noqa: F811
    fresh_config.set_cached_models("openrouter", ["aion-labs/aion-2.0-mini", "aion-labs/aion-2.0"])
    _openrouter_mit_modell(fresh_config, "aion-labs/aion-2.0")
    d = _dialog(qtbot)
    assert d.model_combo.currentText() == "aion-labs/aion-2.0"


def test_set_llm_model_merkt_modell_fuer_den_anbieter(fresh_config):  # noqa: F811
    _openrouter_mit_modell(fresh_config, "aion-labs/aion-2.0")
    fresh_config.set_llm_model("qwen/qwen3-32b")
    assert fresh_config.get_llm_config()["models"]["openrouter"] == "qwen/qwen3-32b"
