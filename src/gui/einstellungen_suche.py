"""
Suchfeld „Einstellung suchen“ und einklappbare Gruppen fuer das Einstellungsfenster (Issue #317).

``EinstellungsSuche`` steht ueber den Reitern. Durchsucht werden die Titel der
Gruppen und die Beschriftungen der Felder darin, in der Sprache der Oberflaeche,
ohne Ruecksicht auf Gross-/Kleinschreibung und Umlaute. Ein Klick auf einen
Treffer wechselt zum Reiter, klappt die Gruppe auf, rollt zu ihr und hebt sie
kurz hervor.

``EinklappGruppe`` verpackt eine ``QGroupBox`` mit einer Ueberschrift zum
Auf- und Zuklappen (Reiter „Erweitert“).

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from PyQt6 import sip
from PyQt6.QtCore import QEvent, QObject, QPoint, QRect, Qt, QTimer
from PyQt6.QtWidgets import (
    QAbstractButton, QFormLayout, QFrame, QGroupBox, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QScrollArea, QSizePolicy, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

from src.gui.farben import stil
from src.i18n import tr
from src.rag.einstellung_finden import EinstellungsOrt

# So viele Treffer zeigt die Liste, ohne selbst zu rollen
SICHTBARE_TREFFER = 8
# Laengere Beschriftungen (Hinweissaetze) werden im Treffer gekuerzt
TEXT_LAENGE = 60
HERVORHEBEN_MS = 1500
# Hinweis an der roten Markierung (Issue #336): Breite und Laenge des uebernommenen Tooltips
HINWEIS_BREITE = 340
TIPP_LAENGE = 240

_UMLAUT_AUS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
_TAGS = re.compile(r"<[^>]+>")
_LEERRAUM = re.compile(r"\s+")


def normalisieren(text: str) -> tuple[str, str]:
    """Zwei Vergleichsformen: Umlaute als Grundbuchstabe (ü -> u) und ausgeschrieben (ü -> ue).

    So findet „ubersicht“ wie „uebersicht“ den Text „Übersicht“, und „menü“
    findet auch ein „Menue“ geschriebenes Wort.
    """
    klein = text.casefold()
    ausgeschrieben = klein.translate(_UMLAUT_AUS)
    zerlegt = unicodedata.normalize("NFKD", klein.replace("ß", "ss"))
    grund = "".join(z for z in zerlegt if not unicodedata.combining(z))
    return grund, ausgeschrieben


def passt(suchtext: str, text: str) -> bool:
    """Ob ``suchtext`` in ``text`` vorkommt (Gross/Klein und Umlaute egal)."""
    s_grund, s_aus = normalisieren(suchtext.strip())
    if not s_grund:
        return False
    t_grund, t_aus = normalisieren(text)
    return s_grund in t_grund or s_aus in t_aus


def _lesbar(text: str) -> str:
    """Beschriftung ohne HTML, Tastenkuerzel-Zeichen und Doppelpunkt am Ende."""
    text = _TAGS.sub(" ", text).replace("&&", "\0").replace("&", "").replace("\0", "&")
    return _LEERRAUM.sub(" ", text).strip().rstrip(":").strip()


class EinklappGruppe(QWidget):
    """Eine Gruppe mit Ueberschrift zum Auf- und Zuklappen; anfangs eingeklappt."""

    def __init__(self, gruppe: QGroupBox, parent: QWidget | None = None):
        super().__init__(parent)
        self.titel = gruppe.title()
        self.gruppe = gruppe
        # Die Ueberschrift steht jetzt auf dem Knopf
        gruppe.setTitle("")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        self.knopf = QToolButton()
        self.knopf.setText(self.titel)
        self.knopf.setAutoRaise(True)
        self.knopf.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        schrift = self.knopf.font()
        schrift.setBold(True)
        self.knopf.setFont(schrift)
        self.knopf.clicked.connect(lambda: self.aufklappen(not self._auf))
        layout.addWidget(self.knopf, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(gruppe)
        self.aufklappen(False)

    def ist_aufgeklappt(self) -> bool:
        return self._auf

    def aufklappen(self, auf: bool = True) -> None:
        self._auf = auf
        self.knopf.setArrowType(Qt.ArrowType.DownArrow if auf else Qt.ArrowType.RightArrow)
        self.knopf.setToolTip(tr("Gruppe einklappen") if auf else tr("Gruppe aufklappen"))
        self.gruppe.setVisible(auf)


@dataclass
class Eintrag:
    """Ein durchsuchbarer Ort: eine Gruppe eines Reiters oder der Reiter selbst."""

    reiter: int
    reiter_titel: str
    ziel: QWidget
    gruppe: str = ""
    texte: list[str] = field(default_factory=list)
    # Das Widget zu jeder Beschriftung in ``texte`` (gleiche Reihenfolge), fuer den Sprung zum Feld
    widgets: list[QWidget] = field(default_factory=list)


def eintraege_sammeln(reiter: QTabWidget) -> list[Eintrag]:
    """Liest Gruppen und Beschriftungen aller Reiter aus den Widgets."""
    eintraege: list[Eintrag] = []
    for index in range(reiter.count()):
        seite = reiter.widget(index)
        inhalt = seite.widget() if isinstance(seite, QScrollArea) else seite
        reiter_titel = _lesbar(reiter.tabText(index))
        allgemein = Eintrag(index, reiter_titel, inhalt)
        je_ziel: dict[QWidget, Eintrag] = {}
        for klapp in inhalt.findChildren(EinklappGruppe):
            je_ziel[klapp] = Eintrag(index, reiter_titel, klapp, _lesbar(klapp.titel))
        for gruppe in inhalt.findChildren(QGroupBox):
            if isinstance(gruppe.parentWidget(), EinklappGruppe):
                continue  # ihr Titel steht an der EinklappGruppe
            je_ziel[gruppe] = Eintrag(index, reiter_titel, gruppe, _lesbar(gruppe.title()))
        for widget in inhalt.findChildren(QLabel) + inhalt.findChildren(QAbstractButton):
            text = _lesbar(widget.text())
            if not text:
                continue
            eltern = widget.parentWidget()
            while eltern is not None and eltern is not inhalt and eltern not in je_ziel:
                eltern = eltern.parentWidget()
            eintrag = je_ziel.get(eltern, allgemein)
            eintrag.texte.append(text)
            eintrag.widgets.append(widget)
        eintraege.append(allgemein)
        eintraege.extend(je_ziel.values())
    return eintraege


def orte_sammeln(reiter: QTabWidget) -> list[EinstellungsOrt]:
    """Reiter, Gruppen und Beschriftungen als reine Daten (Issue #336: Frage zum Programm)."""
    return [EinstellungsOrt(e.reiter_titel, e.gruppe, list(e.texte)) for e in eintraege_sammeln(reiter)]


def _feld_bereich(widget: QWidget) -> QRect:
    """Flaeche des Felds in den Koordinaten seines Eltern-Widgets.

    Bei einer Beschriftung in einer Formularzeile gehoert das Eingabefeld daneben dazu.
    """
    bereich = widget.geometry()
    eltern = widget.parentWidget()
    if eltern is None or not isinstance(widget, QLabel):
        return bereich
    partner = widget.buddy()
    if partner is not None and partner.parentWidget() is eltern:
        return bereich.united(partner.geometry())
    for formular in eltern.findChildren(QFormLayout):
        zeile, rolle = formular.getWidgetPosition(widget)
        if zeile >= 0 and rolle == QFormLayout.ItemRole.LabelRole and formular.parentWidget() is eltern:
            feld = formular.itemAt(zeile, QFormLayout.ItemRole.FieldRole)
            if feld is not None and not feld.geometry().isEmpty():
                return bereich.united(feld.geometry())
    return bereich


class Markierung(QObject):
    """Roter Rahmen um eine Einstellung, darunter ein Hinweis (Issue #336).

    Bleibt stehen, bis das Fenster schliesst, der Hinweis angeklickt oder eine andere
    Stelle gezeigt wird, und folgt der Groesse des Fensters.
    """

    def __init__(self, ziel: QWidget, flaeche: QWidget, text: str, ganz: bool):
        super().__init__(ziel)
        self._ziel = ziel
        self._ganz = ganz  # True: das ganze Ziel (Gruppe) einrahmen, sonst das Feld
        self._eltern = ziel if ganz else (ziel.parentWidget() or ziel)
        self._flaeche = flaeche
        self.rahmen = QFrame(self._eltern)
        self.rahmen.setObjectName("einstellungMarke")
        self.rahmen.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        stil(self.rahmen, "QFrame#einstellungMarke { border: 2px solid $rot; border-radius: 4px; "
                          "background: transparent; }")
        self.hinweis = QLabel(text, flaeche)
        self.hinweis.setObjectName("einstellungHinweis")
        self.hinweis.setWordWrap(True)
        self.hinweis.setTextFormat(Qt.TextFormat.PlainText)
        self.hinweis.setCursor(Qt.CursorShape.PointingHandCursor)
        stil(self.hinweis, "QLabel#einstellungHinweis { background: $rot_flaeche; color: $rot_text_dunkel; "
                           "border: 1px solid $rot; border-radius: 4px; padding: 4px 6px; }")
        self.hinweis.installEventFilter(self)
        self._eltern.installEventFilter(self)
        flaeche.installEventFilter(self)
        self.anpassen()
        self.rahmen.show()
        self.rahmen.raise_()
        self.hinweis.show()
        self.hinweis.raise_()

    def bereich(self) -> QRect:
        """Eingerahmte Flaeche in den Koordinaten des Rahmen-Elterns."""
        if self._ganz:
            return self._ziel.rect()
        return _feld_bereich(self._ziel).adjusted(-4, -3, 4, 3).intersected(self._eltern.rect())

    def anpassen(self) -> None:
        bereich = self.bereich()
        self.rahmen.setGeometry(bereich)
        breite = max(160, min(HINWEIS_BREITE, self._flaeche.width() - 16))
        self.hinweis.setFixedWidth(breite)
        self.hinweis.adjustSize()
        ecke = bereich.bottomLeft()
        if self._eltern is not self._flaeche:
            ecke = self._eltern.mapTo(self._flaeche, ecke)
        x = max(4, min(ecke.x(), self._flaeche.width() - breite - 4))
        y = ecke.y() + 5
        if y + self.hinweis.height() > self._flaeche.height():  # kein Platz darunter: darueber
            y = max(0, ecke.y() - bereich.height() - self.hinweis.height() - 5)
        self.hinweis.move(x, y)

    def entfernen(self) -> None:
        if sip.isdeleted(self):
            return
        for teil in (self.rahmen, self.hinweis):
            if not sip.isdeleted(teil):
                teil.hide()
                teil.deleteLater()
        self.deleteLater()

    def eventFilter(self, obj, event):  # noqa: N802 - Qt-Name
        art = event.type()
        if obj is self.hinweis:
            if art == QEvent.Type.MouseButtonPress:
                self.entfernen()
                return True
        elif art in (QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            QTimer.singleShot(0, self._spaeter_anpassen)
        return super().eventFilter(obj, event)

    def _spaeter_anpassen(self) -> None:
        if sip.isdeleted(self) or sip.isdeleted(self.rahmen) or sip.isdeleted(self.hinweis):
            return
        self.anpassen()


def _kurz(text: str) -> str:
    return text if len(text) <= TEXT_LAENGE else text[:TEXT_LAENGE - 1].rstrip() + "…"


def treffer_suchen(eintraege: list[Eintrag], suchtext: str) -> list[tuple[str, Eintrag]]:
    """Treffer als (Anzeigetext „Reiter › Gruppe“, Eintrag); je Ort hoechstens einer."""
    treffer: list[tuple[str, Eintrag]] = []
    for eintrag in eintraege:
        teile = [eintrag.reiter_titel] + ([eintrag.gruppe] if eintrag.gruppe else [])
        if passt(suchtext, eintrag.gruppe or eintrag.reiter_titel):
            treffer.append((" › ".join(teile), eintrag))
            continue
        fund = next((t for t in eintrag.texte if passt(suchtext, t)), None)
        if fund is not None:
            treffer.append((" › ".join(teile + [_kurz(fund)]), eintrag))
    return treffer


class EinstellungsSuche(QWidget):
    """Suchfeld mit Trefferliste ueber den Reitern des Einstellungsfensters."""

    def __init__(self, reiter: QTabWidget, parent: QWidget | None = None):
        super().__init__(parent)
        self._reiter = reiter
        # Rote Markierung nach „Einstellung zeigen“ aus dem Chat (Issue #336)
        self.markierung: Markierung | None = None
        # Nur so hoch wie Feld und Trefferliste; den Rest bekommen die Reiter
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.feld = QLineEdit()
        self.feld.setPlaceholderText(tr("Einstellung suchen …"))
        self.feld.setToolTip(tr(
            "Sucht in den Überschriften und Beschriftungen aller Reiter.\n"
            "Ein Klick auf einen Treffer öffnet die Stelle."
        ))
        self.feld.setClearButtonEnabled(True)
        self.feld.textChanged.connect(self._suchen)
        self.feld.installEventFilter(self)
        layout.addWidget(self.feld)

        self.liste = QListWidget()
        self.liste.setVisible(False)
        self.liste.itemClicked.connect(self._springen)
        self.liste.installEventFilter(self)
        layout.addWidget(self.liste)

        self.nichts_label = QLabel(tr("Nichts gefunden"))
        stil(self.nichts_label, "color: $grau_hinweis;")
        self.nichts_label.setVisible(False)
        layout.addWidget(self.nichts_label)

    # ------------------------------------------------------------------ Suche

    def _suchen(self, text: str) -> None:
        self.liste.clear()
        leer = not text.strip()
        treffer = [] if leer else treffer_suchen(eintraege_sammeln(self._reiter), text)
        for anzeige, eintrag in treffer:
            item = QListWidgetItem(anzeige)
            item.setData(Qt.ItemDataRole.UserRole, eintrag)
            self.liste.addItem(item)
        if treffer:
            self.liste.setCurrentRow(0)
            zeilen = min(len(treffer), SICHTBARE_TREFFER)
            self.liste.setFixedHeight(zeilen * self.liste.sizeHintForRow(0) + 2 * self.liste.frameWidth())
        self.liste.setVisible(bool(treffer))
        self.nichts_label.setVisible(not leer and not treffer)

    def treffer_texte(self) -> list[str]:
        return [self.liste.item(i).text() for i in range(self.liste.count())]

    # ------------------------------------------------------------------ Sprung

    def springen(self, zeile: int = -1) -> bool:
        """Oeffnet den Treffer in ``zeile`` (ohne Angabe: den markierten)."""
        item = self.liste.item(zeile) if zeile >= 0 else self.liste.currentItem()
        if item is None:
            return False
        self._springen(item)
        return True

    def _springen(self, item: QListWidgetItem) -> None:
        eintrag: Eintrag = item.data(Qt.ItemDataRole.UserRole)
        self._reiter.setCurrentIndex(eintrag.reiter)
        ziel = eintrag.ziel
        if isinstance(ziel, EinklappGruppe):
            ziel.aufklappen()
        # Erst nach dem naechsten Layout-Durchlauf stimmen Lage und Groesse
        QTimer.singleShot(0, lambda: self._zeigen(eintrag))

    def zeige_ort(self, reiter_titel: str, gruppe: str = "", feld: str = "") -> bool:
        """Springt zu einer Einstellung und markiert sie rot, mit Hinweis (Issue #336).

        ``feld`` ist die Beschriftung des Felds; fehlt sie oder gibt es sie nicht (mehr),
        wird die Gruppe markiert, ohne Gruppe nur der Reiter gezeigt. False, wenn es
        nicht einmal den Reiter gibt.
        """
        eintraege = [e for e in eintraege_sammeln(self._reiter) if e.reiter_titel == reiter_titel]
        eintrag = next((e for e in eintraege if e.gruppe == gruppe), None)
        if eintrag is None:
            eintrag = next((e for e in eintraege if not e.gruppe), None)
            feld = ""
        if eintrag is None:
            return False
        self._reiter.setCurrentIndex(eintrag.reiter)
        if isinstance(eintrag.ziel, EinklappGruppe):
            eintrag.ziel.aufklappen()
        widget = next((w for t, w in zip(eintrag.texte, eintrag.widgets) if t == feld), None) if feld else None
        self._marke_entfernen()
        # Erst nach dem naechsten Layout-Durchlauf stimmen Lage und Groesse
        QTimer.singleShot(0, lambda: self._markieren(eintrag, widget))
        return True

    def _marke_entfernen(self) -> None:
        marke = self.markierung
        self.markierung = None
        if marke is not None and not sip.isdeleted(marke):
            marke.entfernen()

    def _markieren(self, eintrag: Eintrag, widget: QWidget | None) -> None:
        if sip.isdeleted(self) or sip.isdeleted(eintrag.ziel):
            return  # Fenster inzwischen geschlossen
        if widget is not None and (sip.isdeleted(widget) or widget.isHidden()):
            widget = None  # z. B. ein Feld, das es nur bei einem anderen Anbieter gibt
        seite = self._reiter.widget(eintrag.reiter)
        rollt = isinstance(seite, QScrollArea)
        inhalt = seite.widget() if rollt else seite
        ziel = widget or eintrag.ziel
        if ziel is inhalt:  # der Reiter selbst: nichts zu markieren
            if rollt:
                seite.verticalScrollBar().setValue(0)
            return
        if inhalt.layout() is not None:
            inhalt.layout().activate()
        if rollt:
            oben = eintrag.ziel.mapTo(inhalt, QPoint(0, 0)).y() if eintrag.ziel is not inhalt else 0
            seite.verticalScrollBar().setValue(max(0, oben - 8))
            seite.ensureWidgetVisible(ziel, 0, 70)
        name = _lesbar(widget.text()) if widget is not None else eintrag.gruppe
        text = tr("Hier: {name}").format(name=_kurz(name))
        tipp = _LEERRAUM.sub(" ", _TAGS.sub(" ", ziel.toolTip() or "")).strip()
        if tipp:
            text += "\n" + (tipp if len(tipp) <= TIPP_LAENGE else tipp[:TIPP_LAENGE - 1].rstrip() + "…")
        self._marke_entfernen()
        self.markierung = Markierung(ziel, inhalt, text, ganz=widget is None)

    def _zeigen(self, eintrag: Eintrag) -> None:
        ziel = eintrag.ziel
        if sip.isdeleted(self) or sip.isdeleted(ziel):
            return  # Fenster inzwischen geschlossen
        seite = self._reiter.widget(eintrag.reiter)
        if not isinstance(seite, QScrollArea):
            if eintrag.gruppe:
                self._hervorheben(ziel)
            return
        inhalt = seite.widget()
        if ziel is inhalt:
            seite.verticalScrollBar().setValue(0)
            return
        oben = ziel.mapTo(inhalt, QPoint(0, 0)).y()
        seite.verticalScrollBar().setValue(max(0, oben - 8))
        self._hervorheben(ziel)

    def _hervorheben(self, ziel: QWidget) -> None:
        """Zeichnet fuer kurze Zeit einen farbigen Rahmen um die Gruppe."""
        rahmen = QFrame(ziel)
        rahmen.setObjectName("einstellungTreffer")
        rahmen.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        stil(rahmen, "QFrame#einstellungTreffer { border: 2px solid $akzent; border-radius: 4px; "
                     "background: transparent; }")
        rahmen.setGeometry(ziel.rect())
        rahmen.show()
        rahmen.raise_()
        QTimer.singleShot(HERVORHEBEN_MS, rahmen.deleteLater)

    # ------------------------------------------------------------------ Tasten

    def eventFilter(self, obj, event):  # noqa: N802 - Qt-Name
        """Eingabe, Pfeil und Esc bleiben bei der Suche.

        Ohne das loeste die Eingabetaste den Vorgabeknopf „Speichern“ des
        Fensters aus und Esc schloesse es.
        """
        if event.type() == QEvent.Type.KeyPress and obj in (self.feld, self.liste):
            taste = event.key()
            if taste in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.springen()
                return True
            if taste == Qt.Key.Key_Escape and self.feld.text():
                self.feld.clear()
                self.feld.setFocus()
                return True
            if obj is self.feld and taste == Qt.Key.Key_Down and self.liste.count():
                self.liste.setFocus()
                return True
        return super().eventFilter(obj, event)
