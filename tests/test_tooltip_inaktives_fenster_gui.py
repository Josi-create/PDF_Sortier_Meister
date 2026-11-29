"""Issue #388: Tooltips erscheinen auch, wenn das Hauptfenster gerade nicht aktiv ist.

Qt zeigt einen Tooltip nur, wenn das Fenster aktiv ist oder WA_AlwaysShowToolTips
traegt. Im Live-Test erschien auf den Vorschlagskacheln kein Hinweis, vermutlich weil
ein anderes Fenster (Aufnahmeprogramm) vorne war. Der Test loest den Tooltip ueber
den echten Weg aus (Mausbewegung -> Qt-Zeitgeber -> QHelpEvent), nicht per showText.
"""
from __future__ import annotations

import pytest
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QToolTip, QVBoxLayout, QWidget

from src.gui.vorschlag_liste import VorschlagZeile
from tests.test_main_window_gui import fresh_singletons, main_window  # noqa: F401 (Fixtures)


def test_hauptfenster_zeigt_tooltips_auch_inaktiv(main_window):  # noqa: F811
    assert main_window.testAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips)


def _sichtbare_tooltips() -> list[str]:
    return [w.text() for w in QApplication.topLevelWidgets()
            if w.metaObject().className() == "QTipLabel" and w.isVisible()]


@pytest.fixture
def ohne_tooltip_animation():
    app = QApplication.instance()
    effekte = {e: app.isEffectEnabled(e) for e in (Qt.UIEffect.UI_AnimateTooltip, Qt.UIEffect.UI_FadeTooltip)}
    for e in effekte:
        QApplication.setEffectEnabled(e, False)
    yield
    QToolTip.hideText()
    for e, an in effekte.items():
        QApplication.setEffectEnabled(e, an)


def test_vorschlagskachel_zeigt_tooltip_wenn_anderes_fenster_aktiv(qtbot, tmp_path, ohne_tooltip_animation):
    fenster = QWidget()
    fenster.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips)  # wie MainWindow (Test oben)
    qtbot.addWidget(fenster)
    zeile = VorschlagZeile(tmp_path / "Ablage" / "Ziel")
    zeile.is_suggestion = True
    QVBoxLayout(fenster).addWidget(zeile)
    fenster.resize(400, 80)
    fenster.show()
    qtbot.waitExposed(fenster)

    anderes = QWidget()  # z. B. ein Aufnahmeprogramm im Vordergrund
    qtbot.addWidget(anderes)
    anderes.show()
    anderes.activateWindow()
    qtbot.waitExposed(anderes)
    if fenster.isActiveWindow():
        pytest.skip("Fenstersystem laesst das Testfenster aktiv; Fall 'inaktiv' nicht herstellbar")

    # Ueber das QWindow: das Widget-mouseMove setzt nur den echten Mauszeiger, und der
    # landet womoeglich auf dem anderen Fenster
    mitte = zeile.mapTo(fenster, zeile.rect().center())
    QTest.mouseMove(fenster.windowHandle(), mitte - QPoint(5, 0))
    QTest.mouseMove(fenster.windowHandle(), mitte)
    qtbot.waitUntil(lambda: any(str(tmp_path / "Ablage" / "Ziel") in t for t in _sichtbare_tooltips()),
                    timeout=3000)
