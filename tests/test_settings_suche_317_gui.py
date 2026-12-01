"""GUI-Tests: Suchfeld „Einstellung suchen“ und Reiter „Erweitert“ (Issue #317)."""
from __future__ import annotations

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QGroupBox, QScrollArea

from src.gui.einstellungen_suche import EinklappGruppe, passt
from src.gui.settings_dialog import SettingsDialog


@pytest.fixture
def fresh_config(monkeypatch, tmp_path):
    from src.utils import config as cfg_mod
    from src.utils import database as db_mod
    from src.ml import classifier as cl_mod
    from src.ml import hybrid_classifier as hc_mod
    from src.core import pdf_cache as pc_mod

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


@pytest.fixture
def dialog(qtbot, fresh_config):
    d = SettingsDialog()
    qtbot.addWidget(d)
    return d


def _reiter(d: SettingsDialog) -> list[str]:
    return [d.tab_widget.tabText(i) for i in range(d.tab_widget.count())]


def _aktueller_reiter(d: SettingsDialog) -> str:
    return d.tab_widget.tabText(d.tab_widget.currentIndex())


def _klappgruppen(d: SettingsDialog) -> dict[str, EinklappGruppe]:
    return {g.titel: g for g in d.findChildren(EinklappGruppe)}


# ---------------------------------------------------------------- Vergleich ohne Umlaute

@pytest.mark.parametrize("suchtext", ["Übersicht", "übersicht", "ubersicht", "UEBERSICHT", " sicht "])
def test_passt_ohne_gross_klein_und_umlaute(suchtext):
    assert passt(suchtext, "Die Übersicht")


def test_passt_findet_ausgeschriebene_umlaute_im_text():
    assert passt("menü", "Im Rechtsklick-Menue des Explorers anzeigen")
    assert passt("strasse", "Straße")
    assert not passt("neu", "Menü")
    assert not passt("   ", "Menü")


# ---------------------------------------------------------------- Reiter „Erweitert“

def test_reiter_erweitert_steht_am_ende(dialog):
    assert _reiter(dialog)[-2:] == ["Suche", "Erweitert"]


def test_seltene_gruppen_liegen_eingeklappt_in_erweitert(dialog):
    gruppen = _klappgruppen(dialog)
    erwartet = {"PDF-Analyse-Cache", "Updates", "Backup-Erinnerung", "Unterstützen", "Debug / Zurücksetzen"}
    assert erwartet <= set(gruppen)
    erweitert = dialog.tab_widget.widget(dialog.tab_widget.count() - 1)
    assert isinstance(erweitert, QScrollArea)
    for gruppe in gruppen.values():
        assert erweitert.isAncestorOf(gruppe)
        assert not gruppe.ist_aufgeklappt()
        assert gruppe.gruppe.isHidden()


def test_allgemein_behaelt_die_haeufigen_gruppen(dialog):
    assert dialog.show_tab("Allgemein")
    titel = {g.title() for g in dialog.tab_widget.currentWidget().findChildren(QGroupBox)}
    assert {"Sprache / Language", "Darstellung", "Scannen", "Fotos entzerren (Rechtsklick auf ein Bild)",
            "PDF öffnen (Doppelklick auf ein Thumbnail)", "Original nach dem Umwandeln und Trennen"} <= titel
    assert not {"Updates", "Backup-Erinnerung", "PDF-Analyse-Cache"} & titel


def test_gruppe_klappt_per_klick_auf_und_zu(dialog, qtbot):
    gruppe = _klappgruppen(dialog)["Updates"]
    qtbot.mouseClick(gruppe.knopf, Qt.MouseButton.LeftButton)
    assert gruppe.ist_aufgeklappt() and not gruppe.gruppe.isHidden()
    assert gruppe.knopf.arrowType() == Qt.ArrowType.DownArrow
    qtbot.mouseClick(gruppe.knopf, Qt.MouseButton.LeftButton)
    assert not gruppe.ist_aufgeklappt() and gruppe.gruppe.isHidden()


def test_einstellungen_in_erweitert_werden_weiter_gespeichert(dialog, qtbot):
    """Die Felder sind nur umgezogen: Laden und Speichern wirken wie bisher, auch eingeklappt."""
    dialog.backup_days_spin.setValue(77)
    dialog.update_check_checkbox.setChecked(not dialog.update_check_checkbox.isChecked())
    erwartet = dialog.update_check_checkbox.isChecked()
    dialog._apply_settings()
    neu = SettingsDialog()
    qtbot.addWidget(neu)
    assert neu.backup_days_spin.value() == 77
    assert neu.update_check_checkbox.isChecked() == erwartet


# ---------------------------------------------------------------- Suchfeld

def test_suche_findet_gruppe_und_springt_hin(dialog, qtbot):
    suche = dialog.einstellungs_suche
    dialog.show()
    qtbot.waitExposed(dialog)
    assert suche.liste.isHidden()

    suche.feld.setText("backup")
    assert suche.treffer_texte() == ["Erweitert › Backup-Erinnerung"]
    assert not suche.liste.isHidden() and suche.nichts_label.isHidden()

    qtbot.mouseClick(suche.liste.viewport(), Qt.MouseButton.LeftButton,
                     pos=suche.liste.visualItemRect(suche.liste.item(0)).center())
    assert _aktueller_reiter(dialog) == "Erweitert"
    gruppe = _klappgruppen(dialog)["Backup-Erinnerung"]
    assert gruppe.ist_aufgeklappt()
    qtbot.waitUntil(lambda: gruppe.findChild(QFrame, "einstellungTreffer") is not None, timeout=2000)
    assert dialog.backup_days_spin.isVisible()


def test_suche_findet_beschriftung_eines_feldes(dialog):
    suche = dialog.einstellungs_suche
    suche.feld.setText("DOPPELTEN dateien")
    assert suche.treffer_texte() == ["Allgemein › Darstellung › Hinweis bei doppelten Dateien"]
    suche.feld.setText("offnen mit")  # ohne Umlaut getippt
    assert "Allgemein › PDF öffnen (Doppelklick auf ein Thumbnail) › Öffnen mit" in suche.treffer_texte()


def test_suche_rollt_zur_gruppe(dialog, qtbot):
    dialog.resize(700, 420)
    dialog.show()
    qtbot.waitExposed(dialog)
    suche = dialog.einstellungs_suche
    suche.feld.setText("Original nach dem Umwandeln")
    assert suche.springen(0)
    assert _aktueller_reiter(dialog) == "Allgemein"
    seite = dialog.tab_widget.currentWidget()
    qtbot.waitUntil(lambda: seite.verticalScrollBar().value() > 0, timeout=2000)


def test_kein_treffer_zeigt_hinweis(dialog, qtbot):
    dialog.show()
    qtbot.waitExposed(dialog)
    suche = dialog.einstellungs_suche
    suche.feld.setText("xyzzy gibt es nicht")
    assert suche.liste.isHidden()
    assert suche.nichts_label.isVisible() and suche.nichts_label.text() == "Nichts gefunden"
    suche.feld.clear()
    assert suche.nichts_label.isHidden() and suche.liste.isHidden()


def test_eingabetaste_springt_statt_zu_speichern(dialog, qtbot):
    """Die Eingabetaste im Suchfeld darf den Vorgabeknopf „Speichern“ nicht ausloesen."""
    dialog.show()
    qtbot.waitExposed(dialog)
    suche = dialog.einstellungs_suche
    suche.feld.setText("Updates")
    qtbot.keyClick(suche.feld, Qt.Key.Key_Return)
    assert dialog.isVisible()
    assert _aktueller_reiter(dialog) == "Erweitert"
    assert _klappgruppen(dialog)["Updates"].ist_aufgeklappt()
    # Esc leert zuerst das Suchfeld, das Fenster bleibt offen
    qtbot.keyClick(suche.feld, Qt.Key.Key_Escape)
    assert suche.feld.text() == "" and dialog.isVisible()


def test_suche_auf_englisch(qtbot, fresh_config):
    """Durchsucht wird, was auf dem Bildschirm steht: hier die englischen Texte."""
    from src import i18n

    i18n.set_language("en")
    try:
        d = SettingsDialog()
        qtbot.addWidget(d)
        d.einstellungs_suche.feld.setText("backup")
        assert "Advanced › Backup reminder" in d.einstellungs_suche.treffer_texte()
        assert d.einstellungs_suche.feld.placeholderText() == "Search settings …"
    finally:
        i18n.set_language("de")
