"""Kopfzeile ueber den Kacheln: Ordnername, der bei Platzmangel lesbar bleibt (Issue #269).

Issue #342: Reicht die Breite nicht fuer Ordnername und Auswahlfelder nebeneinander
(kleinste Spaltenbreite 300 px), stehen die Auswahlfelder in einer zweiten Zeile.
"""
from __future__ import annotations

from PyQt6.QtCore import QEvent, QSize, Qt
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QComboBox, QGridLayout, QLabel, QWidget

# Rechter Block der Kopfzeile: Anzahl (sehr klein) ueber den Auswahlfeldern. Zusammen
# 28 px - so hoch waren die Navigationsknoepfe, die bis Issue #342 links daneben standen;
# damit wird die Zeile mit keiner Schrift hoeher als vorher.
KOPF_ZAHL_SCHRIFT = 9
KOPF_ZAHL_HOEHE = 10
KOPF_AUSWAHL_HOEHE = 18
KOPF_ZEILEN_HOEHE = KOPF_ZAHL_HOEHE + KOPF_AUSWAHL_HOEHE


class OrdnerTitel(QLabel):
    """Einzeilige Ueberschrift "PDFs in: <Ordner>", die den Ordnernamen bevorzugt.

    Reicht der Platz nicht fuer den ganzen Text, steht nur der Ordnername da; ist
    auch der zu lang, bleibt sein rechter Teil stehen ("…Rechnungen 2026").
    ``text()`` liefert weiter den ganzen Text. Die Mindestbreite ist gedeckelt,
    damit ein langer Name die Spalte nicht verbreitert (Issue #188).
    """

    MINDESTBREITE = 40
    # Bis zu dieser Breite geht der Ordnername vor den Auswahlfeldern daneben
    VORRANG_BREITE = 130

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._kurz = ""

    def setText(self, text: str) -> None:
        self._kurz = ""
        super().setText(text)

    def setze_ordner(self, text: str, ordnername: str) -> None:
        """Setzt den ganzen Text und den Ordnernamen, der bei Platzmangel allein steht."""
        super().setText(text)
        self._kurz = ordnername
        self.updateGeometry()
        self.update()

    def angezeigter_text(self) -> str:
        """Der Text, der bei der aktuellen Breite gemalt wird."""
        breite = self.contentsRect().width()
        fm = self.fontMetrics()
        if fm.horizontalAdvance(self.text()) <= breite:
            return self.text()
        return fm.elidedText(self._kurz or self.text(), Qt.TextElideMode.ElideLeft, breite)

    def minimumSizeHint(self) -> QSize:
        raender = self.contentsMargins()
        bedarf = self.fontMetrics().horizontalAdvance(self._kurz) + raender.left() + raender.right()
        breite = max(self.MINDESTBREITE, min(bedarf, self.VORRANG_BREITE))
        return QSize(breite, super().minimumSizeHint().height())

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(
            self.contentsRect(),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            self.angezeigter_text(),
        )
        painter.end()


class KachelKopf(QWidget):
    """Kopfzeile ueber den Kacheln: Ordnername, Anzahl und die beiden Auswahlfelder (Issue #342).

    Einzeilig (wie seit Issue #269), solange der Ordnername und beide Auswahlfelder in
    voller Breite nebeneinander passen: Name links, rechts die Anzahl ueber den
    Auswahlfeldern. Sonst zweizeilig: oben Name und Anzahl, darunter die Auswahlfelder
    ueber die ganze Breite. So bleibt bei der kleinsten Spaltenbreite (300 px) alles
    lesbar, auf Deutsch und auf Englisch. Gerechnet wird mit dem laengsten Eintrag der
    Auswahlfelder, nicht mit dem gewaehlten: Die Zeile springt nicht beim Umstellen.
    """

    ABSTAND = 4
    ZEILEN_ABSTAND = 2

    def __init__(self, titel: OrdnerTitel, zahl: QLabel, ansicht: QComboBox,
                 reihenfolge: QComboBox, parent=None):
        super().__init__(parent)
        self.titel = titel
        self.zahl = zahl
        self.ansicht = ansicht
        self.reihenfolge = reihenfolge
        self._einzeilig = None  # noch nicht angeordnet
        self._raster = QGridLayout(self)
        self._raster.setContentsMargins(0, 0, 0, 0)
        self._raster.setHorizontalSpacing(self.ABSTAND)
        self.titel.setMinimumHeight(KOPF_ZEILEN_HOEHE)
        self.anordnen()

    @property
    def einzeilig(self) -> bool:
        return bool(self._einzeilig)

    def _bedarf_einzeilig(self) -> int:
        """Breite, ab der Ordnername und beide Auswahlfelder ungekuerzt nebeneinander passen."""
        return (
            self.titel.minimumSizeHint().width()
            + self.ansicht.sizeHint().width()
            + self.reihenfolge.sizeHint().width()
            + 2 * self.ABSTAND
        )

    def anordnen(self) -> None:
        """Waehlt ein- oder zweizeilig nach der aktuellen Breite und dem Ordnernamen."""
        einzeilig = self.width() >= self._bedarf_einzeilig()
        # Die Ansicht hat nur kurze Eintraege: nie schmaler als ihr laengster. Die
        # Reihenfolge ebenso, solange alles in einer Zeile steht; zweizeilig bekommt
        # sie den Rest der Zeile (bei 300 px mehr, als ihr laengster Eintrag braucht).
        for auswahl, mindest in (
            (self.ansicht, self.ansicht.sizeHint().width()),
            (self.reihenfolge, self.reihenfolge.sizeHint().width() if einzeilig else 0),
        ):
            if auswahl.minimumWidth() != mindest:
                auswahl.setMinimumWidth(mindest)
        if einzeilig == self._einzeilig:
            return
        self._einzeilig = einzeilig
        raster = self._raster
        for teil in (self.titel, self.zahl, self.ansicht, self.reihenfolge):
            raster.removeWidget(teil)
        if einzeilig:
            raster.setVerticalSpacing(0)
            raster.addWidget(self.titel, 0, 0, 2, 1)
            raster.addWidget(self.zahl, 0, 1, 1, 2)
            raster.addWidget(self.ansicht, 1, 1)
            raster.addWidget(self.reihenfolge, 1, 2)
            strecken = (1, 0, 0)
        else:
            raster.setVerticalSpacing(self.ZEILEN_ABSTAND)
            raster.addWidget(self.titel, 0, 0, 1, 2)
            raster.addWidget(self.zahl, 0, 2)
            raster.addWidget(self.ansicht, 1, 0)
            raster.addWidget(self.reihenfolge, 1, 1, 1, 2)
            strecken = (0, 1, 0)
        for spalte, faktor in enumerate(strecken):
            raster.setColumnStretch(spalte, faktor)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.anordnen()

    def event(self, event) -> bool:
        # ein neuer Ordnername (updateGeometry des Titels) kann die Anordnung aendern
        if event.type() == QEvent.Type.LayoutRequest:
            self.anordnen()
        return super().event(event)
