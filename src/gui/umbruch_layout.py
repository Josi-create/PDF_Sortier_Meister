"""Zeile, die bei wenig Platz umbricht (Issue #384).

Wie ein ``QHBoxLayout`` von links nach rechts; passt ein Widget nicht mehr in
die Zeile, beginnt eine neue. Die Mindestbreite ist damit die des breitesten
Widgets und nicht die Summe aller. Verborgene Widgets nehmen keinen Platz ein.
"""
from __future__ import annotations

from PyQt6.QtCore import QPoint, QRect, QSize, Qt
from PyQt6.QtWidgets import QLayout, QLayoutItem


class UmbruchLayout(QLayout):
    def __init__(self, parent=None, abstand: int = 6) -> None:
        super().__init__(parent)
        self._eintraege: list[QLayoutItem] = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(abstand)

    # ------------------------------------------------------------------ QLayout

    def addItem(self, item: QLayoutItem) -> None:  # noqa: N802 (Qt-API)
        self._eintraege.append(item)

    def count(self) -> int:
        return len(self._eintraege)

    def itemAt(self, index: int):  # noqa: N802 (Qt-API)
        return self._eintraege[index] if 0 <= index < len(self._eintraege) else None

    def takeAt(self, index: int):  # noqa: N802 (Qt-API)
        return self._eintraege.pop(index) if 0 <= index < len(self._eintraege) else None

    def expandingDirections(self):  # noqa: N802 (Qt-API)
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802 (Qt-API)
        return True

    def heightForWidth(self, breite: int) -> int:  # noqa: N802 (Qt-API)
        return self._anordnen(QRect(0, 0, breite, 0), setzen=False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802 (Qt-API)
        super().setGeometry(rect)
        self._anordnen(rect, setzen=True)

    def sizeHint(self) -> QSize:  # noqa: N802 (Qt-API)
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802 (Qt-API)
        groesse = QSize()
        for e in self._eintraege:
            if not e.isEmpty():
                groesse = groesse.expandedTo(e.minimumSize())
        m = self.contentsMargins()
        return groesse + QSize(m.left() + m.right(), m.top() + m.bottom())

    # ------------------------------------------------------------------ Anordnung

    def zeilen(self, breite: int) -> int:
        """Anzahl der Zeilen bei dieser Breite (fuer Tests)."""
        return self._anordnen(QRect(0, 0, breite, 0), setzen=False, zaehlen=True)

    def _anordnen(self, rect: QRect, setzen: bool, zaehlen: bool = False) -> int:
        m = self.contentsMargins()
        bereich = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, zeilenhoehe, zeilen = bereich.x(), bereich.y(), 0, 0
        abstand = self.spacing()
        for e in self._eintraege:
            if e.isEmpty():      # verborgenes Widget
                continue
            g = e.sizeHint()
            if x > bereich.x() and x + g.width() > bereich.right() + 1:
                x = bereich.x()
                y += zeilenhoehe + abstand
                zeilenhoehe = 0
            if zeilenhoehe == 0:
                zeilen += 1
            if setzen:
                e.setGeometry(QRect(QPoint(x, y), g))
            x += g.width() + abstand
            zeilenhoehe = max(zeilenhoehe, g.height())
        if zaehlen:
            return zeilen
        return y + zeilenhoehe - rect.y() + m.bottom()
