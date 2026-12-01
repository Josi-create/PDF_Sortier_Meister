"""GUI-Tests: Das Mausrad verstellt beim Scrollen keine Felder (Issue #381)."""
from __future__ import annotations

import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtWidgets import (
    QAbstractSpinBox, QApplication, QComboBox, QLineEdit, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from src.gui.mausrad_schutz import mausrad_schuetzen
from src.gui.settings_dialog import SettingsDialog


def _rad(widget: QWidget, schritte: int = -1) -> None:
    """Dreht das Mausrad ueber ``widget`` (negativ = nach unten).

    Ein echtes Mausrad-Ereignis reicht Qt vom Feld an die Elternwidgets weiter,
    bis eines es annimmt. Fuer selbst gesendete Ereignisse tut Qt das nicht,
    deshalb bildet die Schleife diese Weitergabe nach.
    """
    ziel = widget
    while ziel is not None:
        mitte = QPointF(ziel.rect().center())
        ereignis = QWheelEvent(
            mitte, QPointF(ziel.mapToGlobal(mitte.toPoint())), QPoint(0, 0), QPoint(0, 120 * schritte),
            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False,
        )
        QApplication.sendEvent(ziel, ereignis)
        if ereignis.isAccepted() or ziel.isWindow():
            return
        ziel = ziel.parentWidget()


@pytest.fixture
def seite(qtbot):
    """Scrollbereich mit Auswahlfeld, Zahlenfeld und Schieber, hoeher als das Fenster."""
    scroll = QScrollArea()
    qtbot.addWidget(scroll)
    inhalt = QWidget()
    layout = QVBoxLayout(inhalt)
    # haelt den Tastaturfokus, damit ihn kein Feld von selbst bekommt
    eingabe = QLineEdit()
    layout.addWidget(eingabe)
    combo = QComboBox()
    combo.addItems(["eins", "zwei", "drei"])
    spin = QSpinBox()
    spin.setRange(0, 100)
    spin.setValue(50)
    schieber = QSlider(Qt.Orientation.Horizontal)
    schieber.setRange(0, 100)
    schieber.setValue(50)
    for feld in (combo, spin, schieber):
        layout.addWidget(feld)
    fueller = QWidget()
    fueller.setMinimumHeight(2000)
    layout.addWidget(fueller)
    scroll.setWidget(inhalt)
    scroll.setWidgetResizable(True)
    scroll.resize(300, 200)
    scroll.show()
    qtbot.waitExposed(scroll)
    eingabe.setFocus()
    return scroll, combo, spin, schieber


def test_ohne_schutz_verstellt_das_mausrad_das_feld(seite):
    """Gegenprobe: So verhaelt sich Qt von Haus aus (das ist der Fehler aus #381)."""
    _scroll, combo, _spin, _schieber = seite
    _rad(combo)
    assert combo.currentIndex() == 1


def test_mausrad_ueber_feld_rollt_die_seite(seite):
    scroll, combo, spin, schieber = seite
    assert mausrad_schuetzen(scroll) == 3
    for feld in (combo, spin, schieber):
        vorher = scroll.verticalScrollBar().value()
        _rad(feld)
        assert scroll.verticalScrollBar().value() > vorher
    assert combo.currentIndex() == 0
    assert spin.value() == 50
    assert schieber.value() == 50


def test_mausrad_setzt_keinen_fokus(seite):
    scroll, combo, spin, _schieber = seite
    mausrad_schuetzen(scroll)
    # Nicht-editierbare QComboBox hat unter macOS von Haus aus TabFocus (ebenfalls ohne WheelFocus)
    assert combo.focusPolicy() in (Qt.FocusPolicy.StrongFocus, Qt.FocusPolicy.TabFocus)
    assert spin.focusPolicy() == Qt.FocusPolicy.StrongFocus


def test_feld_mit_fokus_folgt_dem_mausrad(seite, monkeypatch):
    """Angeklickt (Tastaturfokus) laesst sich das Feld weiter mit dem Mausrad bedienen."""
    scroll, combo, spin, _schieber = seite
    mausrad_schuetzen(scroll)
    # offscreen bekommt kein Fenster verlaesslich den Fokus, deshalb gestellt
    monkeypatch.setattr(combo, "hasFocus", lambda: True)
    monkeypatch.setattr(spin, "hasFocus", lambda: True)
    _rad(combo)
    _rad(spin, schritte=1)
    assert combo.currentIndex() == 1
    assert spin.value() == 51


def test_bildlaufleisten_bleiben_unberuehrt(seite):
    scroll, _combo, _spin, _schieber = seite
    mausrad_schuetzen(scroll)
    leiste = scroll.verticalScrollBar()
    _rad(leiste)
    assert leiste.value() > 0


# ---------------------------------------------------------------- Einstellungsfenster

@pytest.fixture
def dialog(qtbot, monkeypatch, tmp_path):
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
    d = SettingsDialog()
    qtbot.addWidget(d)
    return d


def test_einstellungen_oeffnen_mit_bleibt_beim_scrollen(dialog, qtbot):
    """Der Fall aus dem Live-Test: Zeiger steht beim Scrollen ueber „Öffnen mit“."""
    dialog.resize(700, 420)
    assert dialog.show_tab("Allgemein")
    dialog.show()
    qtbot.waitExposed(dialog)
    seite = dialog.tab_widget.currentWidget()
    combo = dialog.pdf_open_mode_combo
    index = combo.currentIndex()
    assert combo.count() > 1 and seite.verticalScrollBar().maximum() > 0
    vorher = seite.verticalScrollBar().value()
    dialog.einstellungs_suche.feld.setFocus()
    _rad(combo)
    _rad(combo, schritte=1)
    _rad(combo)
    _rad(combo)
    assert combo.currentIndex() == index
    assert seite.verticalScrollBar().value() > vorher


def test_alle_felder_der_einstellungen_sind_geschuetzt(dialog):
    """Alle Reiter: Kein Auswahl-, Zahlen- oder Zeitfeld nimmt den Fokus per Mausrad."""
    felder = dialog.findChildren(QComboBox) + dialog.findChildren(QAbstractSpinBox)
    assert len(felder) > 20
    offen = [f.objectName() or type(f).__name__ for f in felder
             if f.focusPolicy() == Qt.FocusPolicy.WheelFocus]
    assert offen == []


def test_kategorie_im_detailbereich_ist_geschuetzt(qtbot, monkeypatch, tmp_path):
    """Die Aufklappliste „Kategorie“ liegt im Scrollbereich des Detailbereichs."""
    from src.gui import detail_panel as dp
    from src.utils import config as cfg_mod

    from tests.conftest import patch_singletons

    fresh = cfg_mod.Config(config_path=tmp_path / "config.json")
    patch_singletons(monkeypatch, {"get_config": lambda: fresh})
    panel = dp.DetailPanel()
    qtbot.addWidget(panel)
    combo = panel._metadata_inputs["subject"]
    assert isinstance(combo, dp._CategoryCombo)
    combo.addItems(["Rechnung", "Vertrag"])
    combo.setCurrentIndex(0)
    _rad(combo)
    assert combo.currentIndex() == 0
    assert combo.focusPolicy() == Qt.FocusPolicy.StrongFocus
