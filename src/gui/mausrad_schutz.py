"""
Mausrad verstellt keine Felder, ueber die man nur hinwegscrollt (Issue #381).

Qt dreht Auswahlfelder, Zahlenfelder und Schieber mit dem Mausrad weiter, sobald
der Zeiger darueber steht, auch ohne Klick. In einem Scrollbereich aendert man so
beim Blaettern eine Einstellung, ohne es zu merken. ``mausrad_schuetzen`` haengt
an diese Felder einen Filter: Das Mausrad wirkt auf ein Feld nur, wenn es den
Tastaturfokus hat (angeklickt oder mit Tab erreicht). Sonst geht das Ereignis an
das Elternwidget weiter, also an den Scrollbereich.

GPL-3.0-or-later - Copyright (c) 2026
"""

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtWidgets import QAbstractSpinBox, QComboBox, QDial, QSlider, QWidget

# Bildlaufleisten (auch ein QAbstractSlider) gehoeren ausdruecklich nicht dazu
FELD_TYPEN = (QComboBox, QAbstractSpinBox, QSlider, QDial)


class _MausradFilter(QObject):
    """Verwirft Mausrad-Ereignisse fuer Felder ohne Tastaturfokus."""

    def eventFilter(self, obj, event):  # noqa: N802 - Qt-Name
        if event.type() == QEvent.Type.Wheel and isinstance(obj, QWidget) and not obj.hasFocus():
            # ignore() + True: Das Feld bekommt das Ereignis nicht, Qt reicht es
            # an das Elternwidget weiter (der Scrollbereich rollt).
            event.ignore()
            return True
        return False


_filter: _MausradFilter | None = None


def _gemeinsamer_filter() -> _MausradFilter:
    global _filter
    if _filter is None:
        _filter = _MausradFilter()
    return _filter


def mausrad_schuetzen(wurzel: QWidget) -> int:
    """Schuetzt ``wurzel`` und alle Felder darin; liefert die Zahl der geschuetzten Felder.

    Mehrfaches Aufrufen schadet nicht. Felder, die spaeter entstehen, brauchen
    einen eigenen Aufruf.
    """
    filter_ = _gemeinsamer_filter()
    felder = [wurzel] if isinstance(wurzel, FELD_TYPEN) else []
    for typ in FELD_TYPEN:
        felder.extend(wurzel.findChildren(typ))
    for feld in felder:
        # Mit WheelFocus (Vorgabe dieser Felder) wuerde schon das Mausrad den
        # Fokus setzen - dann griffe der Schutz nur beim ersten Raster nicht mehr.
        if feld.focusPolicy() == Qt.FocusPolicy.WheelFocus:
            feld.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        feld.removeEventFilter(filter_)
        feld.installEventFilter(filter_)
    return len(felder)
