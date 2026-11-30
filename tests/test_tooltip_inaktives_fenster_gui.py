"""Issue #388: Tooltips erscheinen auch, wenn das Hauptfenster gerade nicht aktiv ist.

Qt zeigt einen Tooltip nur, wenn das Fenster aktiv ist oder WA_AlwaysShowToolTips
traegt. Im Live-Test erschien auf den Vorschlagskacheln kein Hinweis, vermutlich weil
ein anderes Fenster (Aufnahmeprogramm) vorne war. Der Test loest den Tooltip ueber
den echten Weg aus (Mausbewegung -> Qt-Zeitgeber -> QHelpEvent), nicht per showText.
"""
from __future__ import annotations

import pytest
from pytestqt.exceptions import TimeoutError as WarteZeitUeberschritten
from PyQt6.QtCore import QEvent, QObject, QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QToolTip, QVBoxLayout, QWidget

from src.gui.vorschlag_liste import VorschlagZeile
from tests.test_main_window_gui import fresh_singletons, main_window  # noqa: F401 (Fixtures)


def test_hauptfenster_zeigt_tooltips_auch_inaktiv(main_window):  # noqa: F811
    assert main_window.testAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips)


class _TooltipMitschrift(QObject):
    """Merkt sich den Text jedes Hinweisfelds, das Qt anzeigt.

    Nicht die Sichtbarkeit abfragen: Qt schliesst ein Hinweisfeld bei jedem Fokus- oder
    Fensterwechsel im Programm sofort wieder, und auf einem echten Desktop wechselt der
    Vordergrund waehrend der Tests laufend.
    """

    def __init__(self):
        super().__init__()
        self.texte: list[str] = []

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show and obj.metaObject().className() == "QTipLabel":
            self.texte.append(obj.text())
        return False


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
    QTest.qWait(300)  # der Wechsel des aktiven Fensters kommt auf einem echten Desktop verzoegert an

    mitschrift = _TooltipMitschrift()
    QApplication.instance().installEventFilter(mitschrift)
    ziel = str(tmp_path / "Ablage" / "Ziel")
    mitte = zeile.mapTo(fenster, zeile.rect().center())
    try:
        # Mehrere Anlaeufe: Auf einem echten Desktop bricht ein "Maus hat das Fenster verlassen"
        # vom Fenstersystem (der echte Mauszeiger steht woanders) Qts Zeitgeber fuer den Hinweis ab
        for _ in range(4):
            if fenster.isActiveWindow():
                pytest.skip("Fenstersystem laesst das Testfenster aktiv; Fall 'inaktiv' nicht herstellbar")
            # Ueber das QWindow: das Widget-mouseMove setzt nur den echten Mauszeiger, und der
            # landet womoeglich auf dem anderen Fenster
            QTest.mouseMove(fenster.windowHandle(), mitte - QPoint(5, 0))
            QTest.mouseMove(fenster.windowHandle(), mitte)
            try:
                qtbot.waitUntil(lambda: any(ziel in t for t in mitschrift.texte), timeout=2000)
                break
            except WarteZeitUeberschritten:
                continue
        assert any(ziel in t for t in mitschrift.texte), mitschrift.texte
    finally:
        QApplication.instance().removeEventFilter(mitschrift)
