"""GUI-Tests zu Issue #623: Die Einwilligung nennt, was an einen Cloud-Anbieter geht.

Nur der Text ist neu; eine schon erteilte Einwilligung bleibt gueltig.
"""
from __future__ import annotations

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from src import i18n
from src.gui.settings_dialog import SettingsDialog


@pytest.fixture
def config(monkeypatch, tmp_path):
    from src.core import pdf_cache as pc_mod
    from src.ml import classifier as cl_mod
    from src.ml import hybrid_classifier as hc_mod
    from src.utils import config as cfg_mod
    from src.utils import database as db_mod

    from tests.conftest import patch_singletons

    fresh = cfg_mod.Config(config_path=tmp_path / "config.json")
    fresh.set("persist_pdf_cache", False)
    monkeypatch.setattr(pc_mod.PDFCache, "_instance", None)
    patch_singletons(monkeypatch, {
        "get_config": lambda: fresh,
        "get_database": lambda: db_mod.Database(db_path=str(tmp_path / "t.db")),
        "get_classifier": cl_mod.PDFClassifier,
        "get_hybrid_classifier": hc_mod.HybridClassifier,
        "get_pdf_cache": pc_mod.PDFCache,
    })
    return fresh


def _dialog(qtbot) -> SettingsDialog:
    d = SettingsDialog()
    qtbot.addWidget(d)
    return d


def test_liste_nennt_was_gesendet_wird(qtbot, config):
    d = _dialog(qtbot)
    assert "unten genannten Angaben" in d.cloud_consent_check.text()
    text = " ".join(label.text() for label in d.consent_detail_labels)
    for angabe in ("Textauszug", "Datei- und Ordnernamen", "ähnlichen Dokumenten", "Korrespondenten",
                   "Schlagwörter", "Zähler- oder Vertragsnummer", "Firma und E-Mail-Adressen",
                   "Ordner zum Suchindex hinzufügen", "<b>Chat:</b>", "lange Texte", "Trennen", "Bilder der Seiten, nur nach Rückfrage"):
        assert angabe in text, angabe
    # Die genannten Einstellungen heissen wirklich so
    assert "LLM-Vorschläge im Hintergrund vorladen" in text
    assert d.llm_precache_checkbox.text().startswith("LLM-Vorschläge im Hintergrund vorladen")
    assert "Gilt nicht für den Chat" in d.text_limit_spin.toolTip()


def test_liste_auch_ohne_cloud_anbieter_sichtbar(qtbot, config):
    d = _dialog(qtbot)
    assert not d.cloud_consent_check.isEnabled()
    assert all(not label.isHidden() for label in d.consent_detail_labels)


def test_erteilte_einwilligung_bleibt(qtbot, config):
    llm = config.get_llm_config()
    llm.update(provider="openai", cloud_consent=True)
    config.set("llm", llm)
    d = _dialog(qtbot)
    assert d.cloud_consent_check.isChecked()
    d._apply_settings()
    assert config.get_llm_config()["cloud_consent"] is True


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_schmales_fenster_bricht_um(qtbot, config, sprache):
    i18n.set_language(sprache)
    try:
        d = _dialog(qtbot)
    finally:
        i18n.set_language("de")
    assert ("Vorschläge" in d.consent_detail_labels[0].text()) == (sprache == "de")
    d.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    d.resize(d.minimumSize())
    d.show()
    QApplication.processEvents()
    assert d.width() == d.minimumWidth()
    rollbereich = d.tab_widget.widget(0)
    sichtbar = rollbereich.viewport()
    # Andere Zeilen machen den Reiter breiter als das Fenster, der Text bleibt trotzdem ganz lesbar
    d.chat_tools_check.setMinimumWidth(sichtbar.width() + 200)
    QApplication.processEvents()
    QApplication.processEvents()
    assert rollbereich.horizontalScrollBar().maximum() >= 200
    for label in d.consent_detail_labels:
        assert label.wordWrap()
        assert label.height() >= label.heightForWidth(label.width()), label.text()
        rechts = label.mapTo(rollbereich.widget(), label.rect().topRight()).x()
        assert rechts < sichtbar.width(), label.text()
    d.resize(1400, 700)
    QApplication.processEvents()
    QApplication.processEvents()
    assert d.consent_detail_labels[0].width() > sichtbar.width() - 100  # wieder die volle Breite


@pytest.mark.parametrize("provider,aktiv,antwort", [
    ("openai", False, None), ("openai", True, False), ("openai", True, True),
    ("ollama", True, None), ("none", False, None),
])
def test_ordner_index(qtbot, config, monkeypatch, tmp_path, provider, aktiv, antwort):
    from unittest.mock import Mock

    from PyQt6.QtWidgets import QCheckBox, QDialog, QFileDialog, QMessageBox, QWidget

    from src.gui.main_window import MainWindow

    win = QWidget()
    qtbot.addWidget(win)
    win.config = config
    config.set("llm", {"provider": provider})
    win.hybrid_classifier = Mock()
    win.hybrid_classifier.is_llm_available.return_value = provider != "none"
    win.hybrid_classifier.get_llm_provider_name.return_value = "Cloud-Test"
    win._index_pdfs_batch = Mock()
    win._index_folder_im_dienst = Mock()
    (tmp_path / "a.pdf").touch()
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub/b.pdf").touch()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(tmp_path))

    def auswaehlen(dialog):
        ki = next(c for c in dialog.findChildren(QCheckBox) if "KI-Metadaten" in c.text())
        assert ki.isChecked() == (provider == "ollama")
        assert ki.isEnabled() == (provider != "none")
        ki.setChecked(aktiv)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", auswaehlen)
    btn = QMessageBox.StandardButton
    frage = Mock(return_value=btn.Yes if antwort else btn.No)
    monkeypatch.setattr(QMessageBox, "question", frage)
    MainWindow._index_folder_dialog(win)
    if antwort is None:
        frage.assert_not_called()
    else:
        frage.assert_called_once()
        _, _, text, _, default = frage.call_args.args
        assert default == btn.No
        assert all(w in text for w in ("2 PDFs", "Cloud-Test", "Textauszug", "Kosten"))
    assert win._index_pdfs_batch.called == (aktiv and antwort is not False)
    assert win._index_folder_im_dienst.called == (not aktiv)


def test_adresse_entfernt_und_kachelhinweis(qtbot, config):
    import json

    from PyQt6.QtWidgets import QLabel

    config.set("owner_address", "Musterweg 1")
    config.set("owner_name", "Muster")
    config.save()
    config.load()
    assert "owner_address" not in json.loads(config.config_path.read_text(encoding="utf-8"))
    assert config.get("owner_name") == "Muster"
    d = _dialog(qtbot)
    assert not hasattr(d, "owner_address_input")
    assert any("Auswahlfeld „Klein / Mittel / Groß“" in label.text() for label in d.findChildren(QLabel))
