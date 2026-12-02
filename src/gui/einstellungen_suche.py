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
from PyQt6.QtCore import QEvent, QPoint, Qt, QTimer
from PyQt6.QtWidgets import (
    QAbstractButton, QFrame, QGroupBox, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QScrollArea, QSizePolicy, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

from src.gui.farben import stil
from src.i18n import tr

# So viele Treffer zeigt die Liste, ohne selbst zu rollen
SICHTBARE_TREFFER = 8
# Laengere Beschriftungen (Hinweissaetze) werden im Treffer gekuerzt
TEXT_LAENGE = 60
HERVORHEBEN_MS = 1500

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
            je_ziel.get(eltern, allgemein).texte.append(text)
        eintraege.append(allgemein)
        eintraege.extend(je_ziel.values())
    return eintraege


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
