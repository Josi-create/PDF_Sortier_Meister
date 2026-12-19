"""Farbige Bausteine fuer die Namensvorlage (Issue #599).

Die Vorlage ``{datum}_{kontakt}_{betreff}`` erscheint als Zeile farbiger
Bausteine: je Platzhalter eine Farbe und ein Klartext-Name, Trennzeichen und
eigener Text grau. Ein Baustein laesst sich mit der Maus an eine andere Stelle
ziehen und mit × entfernen. Die Zeile zeigt immer genau das Muster des
Textfelds darunter (gleiche Syntax); das Textfeld bleibt die Expertenansicht.

Beim Umsortieren tauschen nur die Bausteine ihre Plaetze, die Trennzeichen
bleiben stehen: aus ``{datum}_{kontakt}-{betreff}`` wird, wenn der Betreff
nach vorn gezogen wird, ``{betreff}_{datum}-{kontakt}``.
"""
from __future__ import annotations

import re

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QPushButton, QFrame, QHBoxLayout, QLabel, QSizePolicy, QToolButton, QWidget,
)

from src.core.filename_placeholders import (
    FOLDER_KEYS,
    PLACEHOLDER_BY_KEY,
    TEXT_KEY,
    placeholder_name,
    split_pattern,
)
from src.gui.farben import stil
from src.gui.umbruch_layout import UmbruchLayout
from src.i18n import tr

KEY, WORT, TRENNER = "key", "wort", "trenner"

# Baustein -> Farbname in src.gui.farben (Flaeche; die Schrift ist weiss)
_FARBE_JE_BAUSTEIN = {
    "datum": "baustein_datum",
    "datum_kompakt": "baustein_datum",
    "jahr": "baustein_datum",
    "monat": "baustein_datum",
    "kategorie": "baustein_kategorie",
    "kontakt": "baustein_kontakt",
    "betreff": "baustein_betreff",
    "initialen": "baustein_initialen",
    "projekt": "baustein_projekt",
    "aktenzeichen": "baustein_aktenzeichen",
    "konto": "baustein_aktenzeichen",
    "einheit": "baustein_einheit",
    "betrag": "baustein_betrag",
    TEXT_KEY: "baustein_frei",
}
FARBE_ORDNER = "baustein_ordner"
FARBE_EIGENER_PLATZHALTER = "baustein_eigen"

_WORT = re.compile(r"([^\W_]+)")


def baustein_farbe(key: str) -> str:
    """Farbname (ohne ``$``) fuer einen Platzhalter; eigene bekommen eine gemeinsame Farbe."""
    key = (key or "").strip().lower()
    if key in FOLDER_KEYS:
        return FARBE_ORDNER
    return _FARBE_JE_BAUSTEIN.get(key, FARBE_EIGENER_PLATZHALTER)


def baustein_stil(key: str, knopf: bool = False) -> str:
    """Stylesheet eines farbigen Bausteins (Knopf zum Anklicken oder Chip in der Zeile)."""
    farbe = baustein_farbe(key)
    if knopf:
        return (
            f"QPushButton {{ background-color: ${farbe}; color: $weiss_schrift; "
            f"border: 1px solid ${farbe}; border-radius: 8px; padding: 2px 9px; font-size: 11px; }}"
            "QPushButton:hover { border: 1px solid $grau_33; }"
        )
    return (f"QFrame#baustein {{ background-color: ${farbe}; border: 1px solid ${farbe}; "
            "border-radius: 9px; }")


def baustein_tooltip(key: str) -> str:
    ph = PLACEHOLDER_BY_KEY.get(key)
    if ph is None:
        return tr("{platzhalter}\nEigener Platzhalter – die KI füllt ihn nach der Bezeichnung.").format(
            platzhalter="{" + key + "}")
    return tr("{platzhalter} – {label}\nBeispiel: {example}").format(
        platzhalter="{" + key + "}", label=ph.label, example=ph.example)


def zerlegen(muster: str) -> list[tuple[str, str]]:
    """Muster -> Liste aus ``(KEY, schluessel)``, ``(WORT, text)``, ``(TRENNER, zeichen)``."""
    teile: list[tuple[str, str]] = []
    for art, wert in split_pattern(muster):
        if art == "key":
            teile.append((KEY, wert))
            continue
        for i, stueck in enumerate(_WORT.split(wert)):
            if stueck:
                teile.append((WORT if i % 2 == 1 else TRENNER, stueck))
    return teile


def zusammensetzen(teile) -> str:
    return "".join("{" + wert + "}" if art == KEY else wert for art, wert in teile)


def ohne(teile, index: int) -> list[tuple[str, str]]:
    """Entfernt einen Eintrag; bei Baustein oder Wort auch ein angrenzendes Trennzeichen.

    Das Trennzeichen davor faellt mit weg, am Anfang das dahinter - sonst blieben
    doppelte oder haengende Trenner stehen.
    """
    teile = list(teile)
    if not 0 <= index < len(teile):
        return teile
    art, _wert = teile[index]
    if art != TRENNER:
        if index > 0 and teile[index - 1][0] == TRENNER:
            del teile[index - 1]
            index -= 1
        elif index + 1 < len(teile) and teile[index + 1][0] == TRENNER:
            del teile[index + 1]
    del teile[index]
    return teile


def verschoben(teile, von: int, nach: int) -> list[tuple[str, str]]:
    """Setzt den Baustein ``von`` an den Platz von ``nach``; Trennzeichen bleiben stehen."""
    teile = list(teile)
    plaetze = [i for i, (art, _w) in enumerate(teile) if art != TRENNER]
    if von not in plaetze or nach not in plaetze or von == nach:
        return teile
    inhalte = [teile[i] for i in plaetze]
    eintrag = inhalte.pop(plaetze.index(von))
    inhalte.insert(plaetze.index(nach), eintrag)
    for platz, inhalt in zip(plaetze, inhalte):
        teile[platz] = inhalt
    return teile


class _Ziehbar:
    """Lokaler Drag mit sichtbarer Kopie. Kein verschachtelter Qt-Eventloop."""

    _druck = None
    _kopie = None
    ziehbar = True

    def mousePressEvent(self, event):
        if self.ziehbar and event.button() == Qt.MouseButton.LeftButton:
            self._druck = event.position().toPoint()
            if isinstance(self, QFrame):
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        punkt = event.position().toPoint()
        if self._druck is None or not event.buttons() & Qt.MouseButton.LeftButton:
            return super().mouseMoveEvent(event)
        if self._kopie is None:
            if (punkt - self._druck).manhattanLength() < QApplication.startDragDistance():
                return
            if isinstance(self, QPushButton):
                self.setDown(False)
            self._kopie = QLabel(self.window())
            self._kopie.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self._kopie.setPixmap(self.grab())
            self._kopie.resize(self.size())
            self._kopie.show()
            if isinstance(self, QFrame):
                from PyQt6.QtWidgets import QGraphicsOpacityEffect
                effekt = QGraphicsOpacityEffect(self)
                effekt.setOpacity(0)
                self.setGraphicsEffect(effekt)
        self._kopie.move(self.mapTo(self.window(), punkt - self._druck))
        self._zeile.markieren(self._zeile.mapFromGlobal(self.mapToGlobal(punkt)), self)

    def mouseReleaseEvent(self, event):
        self._druck = None
        if self._kopie is None:
            return super().mouseReleaseEvent(event)
        if isinstance(self, QFrame):
            self.setGraphicsEffect(None)
        self._kopie.hide()
        self._kopie.deleteLater()
        self._kopie = None
        punkt = self._zeile.mapFromGlobal(event.globalPosition().toPoint())
        self._zeile.markierung_entfernen()
        if self._zeile.rect().contains(punkt):
            self._zeile.einfuegen(self, self._zeile._position(punkt)[0])


class _Chip(_Ziehbar, QFrame):
    """Ein Baustein in der Zeile: Name und ×; Bausteine und Woerter lassen sich ziehen."""

    def __init__(self, zeile: "BausteinZeile", index: int, art: str, wert: str):
        super().__init__(zeile)
        self._zeile = zeile
        self.index = index
        self.art = art
        self.wert = wert
        self._druck: QPoint | None = None
        self.setObjectName("baustein")

        layout = QHBoxLayout(self)
        layout.setSpacing(1)
        self.name_label = QLabel()
        self.entfernen_btn = QToolButton()
        self.entfernen_btn.setText("×")
        self.entfernen_btn.setAutoRaise(True)
        self.entfernen_btn.setCursor(Qt.CursorShape.ArrowCursor)
        self.entfernen_btn.clicked.connect(lambda: zeile.entfernen(self.index))

        if art == KEY:
            layout.setContentsMargins(8, 1, 2, 1)
            self.name_label.setText(placeholder_name(wert))
            self.setToolTip(baustein_tooltip(wert))
            stil(self, baustein_stil(wert))
            stil(self.name_label, "color: $weiss_schrift; font-size: 11px; background: transparent;")
            stil(self.entfernen_btn,
                 "QToolButton { color: $weiss_schrift; border: none; background: transparent; "
                 "font-size: 12px; padding: 0 3px; }")
            self.entfernen_btn.setToolTip(tr("Baustein entfernen"))
        else:
            layout.setContentsMargins(6 if art == WORT else 4, 1, 1, 1)
            self.name_label.setText(wert.replace(" ", "␣") if art == TRENNER else wert)
            self.setToolTip(tr("Trennzeichen") if art == TRENNER else tr("Eigener Text"))
            stil(self, "QFrame#baustein { background-color: $grau_e8; border: 1px solid $grau_cc; "
                       "border-radius: 9px; }")
            stil(self.name_label,
                 "color: $grau_33; font-family: monospace; font-size: 11px; background: transparent;")
            stil(self.entfernen_btn,
                 "QToolButton { color: $grau_66; border: none; background: transparent; "
                 "font-size: 12px; padding: 0 2px; }")
            self.entfernen_btn.setToolTip(tr("Entfernen"))
        layout.addWidget(self.name_label)
        layout.addWidget(self.entfernen_btn)
        if self.ziehbar:
            self.setCursor(Qt.CursorShape.OpenHandCursor)

    @property
    def ziehbar(self) -> bool:
        return self.art != TRENNER

class BausteinKnopf(_Ziehbar, QPushButton):
    """Klick setzt am Cursor ein, Ziehen direkt in die Bausteinzeile."""

    def __init__(self, text, zeile):
        super().__init__(text)
        self._zeile = zeile


class _BausteinLayout(UmbruchLayout):
    """Die Einfügelücke auch bei einem erneuten Layout während des Ziehens behalten."""

    luecke = None

    def setGeometry(self, rect):
        super().setGeometry(rect)
        if self.luecke:
            chips, abstand = self.luecke
            for chip in chips:
                chip.move(chip.x() + abstand, chip.y())


class BausteinZeile(QWidget):
    """Die Namensvorlage als Zeile farbiger Bausteine."""

    muster_geaendert = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._teile: list[tuple[str, str]] = []
        self._chips: list[_Chip] = []
        self._marke = QFrame(self)
        self._marke.setStyleSheet("background: palette(highlight);")
        self._marke.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._marke.hide()
        self._layout = _BausteinLayout(self, abstand=3)
        # volle Breite der Formularzeile; die Hoehe folgt dem Umbruch
        politik = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        politik.setHeightForWidth(True)
        self.setSizePolicy(politik)
        self._leer_label = QLabel(tr("Noch leer – unten einen Baustein anklicken."))
        stil(self._leer_label, "color: $grau_77; font-size: 11px; padding: 3px 0;")
        self._layout.addWidget(self._leer_label)

    # -- Zustand --------------------------------------------------------- #

    def muster(self) -> str:
        return zusammensetzen(self._teile)

    def teile(self) -> list[tuple[str, str]]:
        return list(self._teile)

    def chips(self) -> list[_Chip]:
        return list(self._chips)

    def set_muster(self, muster: str) -> None:
        """Zeile an das Muster angleichen (ohne Signal; gleiche Zeile bleibt stehen)."""
        teile = zerlegen(muster or "")
        if teile == self._teile and (self._chips or not teile):
            return
        self._teile = teile
        self._aufbauen()

    def _aufbauen(self) -> None:
        self.markierung_entfernen()
        for chip in self._chips:
            self._layout.removeWidget(chip)
            chip.hide()
            chip.deleteLater()
        self._chips = []
        for index, (art, wert) in enumerate(self._teile):
            chip = _Chip(self, index, art, wert)
            self._layout.addWidget(chip)
            self._chips.append(chip)
            chip.show()
        self._leer_label.setVisible(not self._teile)
        self._layout.invalidate()
        self._hoehe_anpassen()

    def _hoehe_anpassen(self) -> None:
        """Hoehe fest an den Umbruch binden: ein Formular fragt sie sonst nur einmal ab."""
        hoehe = self._layout.heightForWidth(max(self.width(), 1))
        if hoehe != self.minimumHeight():
            self.setMinimumHeight(hoehe)
            self.setMaximumHeight(hoehe)
        self.updateGeometry()

    def resizeEvent(self, event):  # noqa: N802 (Qt-API)
        super().resizeEvent(event)
        self._hoehe_anpassen()

    def _setzen(self, teile) -> None:
        if list(teile) == self._teile:
            return
        self._teile = list(teile)
        self._aufbauen()
        self.muster_geaendert.emit(self.muster())

    # -- Bedienung ------------------------------------------------------- #

    def entfernen(self, index: int) -> None:
        self._setzen(ohne(self._teile, index))

    def verschieben(self, von: int, nach: int) -> None:
        self._setzen(verschoben(self._teile, von, nach))

    def _position(self, punkt):
        for i, chip in enumerate(self._chips):
            r = chip.geometry()
            if punkt.y() < r.top() or (punkt.y() <= r.bottom() and punkt.x() <= r.center().x()):
                return i, r.left(), r.top(), r.height()
        if not self._chips:
            return 0, 0, 0, self.height()
        r = self._chips[-1].geometry()
        return len(self._chips), r.right() + 2, r.top(), r.height()

    def markierung_entfernen(self):
        self._layout.luecke = None
        self._marke.hide()
        self._layout.setGeometry(self.rect())

    def markieren(self, punkt, quelle):
        self.markierung_entfernen()
        if not self.rect().contains(punkt):
            return
        index, x, y, h = self._position(punkt)
        # Nur die betroffene Zeile auseinanderrücken, ohne einen Umbruch auszulösen.
        rechts = [chip for chip in self._chips[index:] if chip.y() == y]
        # Den Ursprung der Mausereignisse nie mitverschieben. Der gezogene
        # Chip ist währenddessen unsichtbar und schafft Platz für die Lücke.
        ende = self.width()
        if quelle in rechts:
            ende = quelle.geometry().right() + 1
            rechts = rechts[:rechts.index(quelle)]
        if rechts:
            abstand = min(12, max(0, ende - rechts[-1].geometry().right() - 1))
            self._layout.luecke = rechts, abstand
            self._layout.setGeometry(self.rect())
            x += abstand // 2
        self._marke.setGeometry(max(0, min(self.width() - 3, x - 2)), y, 3, h)
        self._marke.raise_()
        self._marke.show()

    def einfuegen(self, quelle, index):
        teile = self.teile()
        if isinstance(quelle, _Chip):
            plaetze = [i for i, (art, _) in enumerate(teile) if art != TRENNER]
            ziel = sum(i < index for i in plaetze if i != quelle.index)
            self.verschieben(quelle.index, plaetze[ziel])
            return
        neu = [(KEY, quelle.property("baustein"))]
        if index and teile[index - 1][0] != TRENNER:
            neu.insert(0, (TRENNER, "_"))
        if index < len(teile) and teile[index][0] != TRENNER:
            neu.append((TRENNER, "_"))
        self._setzen(teile[:index] + neu + teile[index:])
