"""
Favoriten-Leiste ueber der Pfadzeile der PDF-Ansicht (Issue #114)

Flache Knoepfe mit dem Ordnernamen (Tooltip: voller Pfad). Ein Klick oeffnet
den Ordner ueber das Signal ``ordner_geoeffnet`` (das Hauptfenster leitet es
an die zentrale Navigation mit History weiter). Der gerade geoeffnete Ordner
ist hervorgehoben, fehlende Ordner sind grau. Rechtsklick auf einen Knopf:
Entfernen, Umbenennen, verschieben, im Dateimanager oeffnen.

Gespeichert wird in der Konfiguration unter ``"favoriten"`` als Liste von
``{"pfad": ..., "name": ...}``. Ohne Eintraege ist die Leiste ausgeblendet.

Der festgelegte Scan-Ordner ("Neue Scans landen in:") erscheint von selbst vorne
in der Leiste (Issue #636, ``scan_ordner_abgleichen``). Ein so angelegter Eintrag
traegt ``"auto": "scan"``; wird der Scan-Ordner geaendert, ersetzt der neue ihn.
Von Hand gemerkte oder umbenannte Favoriten bleiben immer. Wer den Eintrag
entfernt, bekommt ihn erst nach der naechsten Aenderung des Scan-Ordners wieder
(Merker ``favorit_scan_ordner``: zuletzt abgeglichener Scan-Ordner).

GPL-3.0-or-later - Copyright (c) 2026
"""

import os
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QWidget,
)

from src.gui.farben import stil
from src.gui.hierhin_kopieren import kopier_eintrag
from src.gui.pfad_aktionen import im_dateimanager_zeigen, oeffnen_text
from src.i18n import tr
from src.utils.netzpfad import ist_ordner

AUTO_SCAN = "scan"  # Merker "auto" eines automatisch angelegten Scan-Favoriten (Issue #636)
KONFIG_SCAN_ZULETZT = "favorit_scan_ordner"  # zuletzt abgeglichener Scan-Ordner

FAVORIT_MERKEN_TEXT = tr("★ Als Favorit merken")
FAVORIT_ENTFERNEN_TEXT = tr("Favorit entfernen")
AKTUELLEN_MERKEN_TEXT = tr("Aktuellen Ordner als Favorit merken")


def _schluessel(pfad: Path | str) -> str:
    """Vergleichsschluessel eines Pfads (Gross-/Kleinschreibung unter Windows)."""
    return os.path.normcase(os.path.normpath(str(pfad)))


class _SeitwaertsScroll(QScrollArea):
    """Scrollbereich, dessen Mausrad seitwaerts scrollt."""

    def wheelEvent(self, event):
        leiste = self.horizontalScrollBar()
        delta = event.angleDelta().y() or event.angleDelta().x()
        leiste.setValue(leiste.value() - delta)
        event.accept()


class FavoritenLeiste(QFrame):
    """Buttonleiste mit den Favoriten-Ordnern."""

    ordner_geoeffnet = pyqtSignal(Path)  # Klick auf einen Favoriten
    geaendert = pyqtSignal()  # Liste wurde veraendert
    copy_here_requested = pyqtSignal(Path)  # Rechtsklick "Hierhin kopieren" (Issue #179)

    _STIL = (
        "QPushButton { background-color: $grau_ec; border: 1px solid $grau_b5; "
        "border-radius: 3px; padding: 1px 8px; font-size: 11px; color: $grau_33; }"
        "QPushButton:hover { background-color: $gelb_flaeche; border-color: $gelb_rand; }"
        "QPushButton[aktuell=\"true\"] { background-color: $favorit_aktuell_flaeche; "
        "border-color: $gelb_rand; font-weight: bold; }"
        "QPushButton[fehlt=\"true\"] { color: $grau_99; font-style: italic; }"
    )

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self._config = config
        self._aktuell: Optional[Path] = None
        self.knoepfe: list[QPushButton] = []
        self.auswahl_pruefer = None  # Callable[[], list[Path]], setzt das Hauptfenster (#179)

        # Nur eine Zeile hoch: nie freien Platz der PDF-Ansicht abgreifen
        # (Live-Test: die Leiste wuchs auf die halbe Spaltenhoehe)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        aussen = QHBoxLayout(self)
        aussen.setContentsMargins(6, 0, 6, 0)
        self._scroll = _SeitwaertsScroll()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # Kompakt: kein Scrollbalken (er wuerde die Zeile verdoppeln),
        # seitwaerts scrollt das Mausrad (_SeitwaertsScroll)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFixedHeight(26)
        innen = QWidget()
        self._zeile = QHBoxLayout(innen)
        self._zeile.setContentsMargins(0, 1, 0, 1)
        self._zeile.setSpacing(4)
        self._zeile.addStretch()
        self._scroll.setWidget(innen)
        aussen.addWidget(self._scroll)

        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._leere_flaeche_menue)
        self.aktualisieren()

    # --- Daten ---------------------------------------------------------

    def favoriten(self) -> list[dict]:
        roh = self._config.get("favoriten", []) or []
        return [
            {"pfad": str(e["pfad"]), "name": str(e.get("name") or "")}
            | ({"auto": str(e["auto"])} if e.get("auto") else {})
            for e in roh
            if isinstance(e, dict) and e.get("pfad")
        ]

    def _speichern(self, liste: list[dict]) -> None:
        self._config.set("favoriten", liste)
        self.aktualisieren()
        self.geaendert.emit()

    def _index(self, pfad: Path | str) -> int:
        key = _schluessel(pfad)
        for i, e in enumerate(self.favoriten()):
            if _schluessel(e["pfad"]) == key:
                return i
        return -1

    def ist_favorit(self, pfad: Path | str) -> bool:
        return self._index(pfad) >= 0

    def hinzufuegen(self, pfad: Path | str, name: str = "") -> None:
        if self.ist_favorit(pfad):
            return
        liste = self.favoriten()
        liste.append({"pfad": str(Path(pfad)), "name": name.strip()})
        self._speichern(liste)

    def entfernen(self, pfad: Path | str) -> None:
        i = self._index(pfad)
        if i < 0:
            return
        liste = self.favoriten()
        del liste[i]
        self._speichern(liste)

    def umschalten(self, pfad: Path | str) -> None:
        if self.ist_favorit(pfad):
            self.entfernen(pfad)
        else:
            self.hinzufuegen(pfad)

    def umbenennen(self, pfad: Path | str, name: str) -> None:
        """Setzt den Anzeigenamen; leer = Ordnername."""
        i = self._index(pfad)
        if i < 0:
            return
        liste = self.favoriten()
        liste[i]["name"] = name.strip()
        liste[i].pop("auto", None)  # umbenannt = bewusst gemerkt (Issue #636)
        self._speichern(liste)

    def verschieben(self, pfad: Path | str, richtung: int) -> None:
        """Verschiebt um ``richtung`` Plaetze (-1 nach links, +1 nach rechts)."""
        i = self._index(pfad)
        j = i + richtung
        liste = self.favoriten()
        if i < 0 or not 0 <= j < len(liste):
            return
        liste[i], liste[j] = liste[j], liste[i]
        self._speichern(liste)

    def scan_ordner_abgleichen(self, scan_ordner: Optional[Path | str]) -> bool:
        """Den festgelegten Scan-Ordner vorne als Favoriten zeigen (Issue #636).

        Wirkt nur, wenn sich der Scan-Ordner seit dem letzten Abgleich geaendert
        hat (beim ersten Aufruf auch fuer Bestandsnutzer). Dann wird der alte
        automatische Eintrag entfernt und der neue Ordner vorne eingetragen,
        sofern er nicht schon Favorit ist. Ein nicht erreichbarer Ordner
        (Laufwerk/NAS getrennt) wird spaeter erneut versucht. Liefert True, wenn
        sich die Liste geaendert hat.
        """
        scan = str(scan_ordner or "").strip()
        zuletzt = str(self._config.get(KONFIG_SCAN_ZULETZT, "") or "").strip()
        if (_schluessel(scan) if scan else "") == (_schluessel(zuletzt) if zuletzt else ""):
            return False
        if scan and not ist_ordner(scan):
            return False
        vorher = self.favoriten()
        liste = [e for e in vorher if e.get("auto") != AUTO_SCAN]
        if scan and not any(_schluessel(e["pfad"]) == _schluessel(scan) for e in liste):
            liste.insert(0, {"pfad": str(Path(scan)), "name": "", "auto": AUTO_SCAN})
        self._config.set(KONFIG_SCAN_ZULETZT, scan, auto_save=False)
        if liste == vorher:
            self._config.save()
            return False
        self._speichern(liste)
        return True

    # --- Anzeige -------------------------------------------------------

    @staticmethod
    def anzeigename(eintrag: dict) -> str:
        if eintrag["name"]:
            return eintrag["name"]
        p = Path(eintrag["pfad"])
        return p.name or str(p)

    def set_aktueller_ordner(self, ordner: Optional[Path | str]) -> None:
        self._aktuell = Path(ordner) if ordner else None
        self.aktualisieren()

    def aktualisieren(self) -> None:
        for k in self.knoepfe:
            self._zeile.removeWidget(k)
            k.deleteLater()
        self.knoepfe = []
        liste = self.favoriten()
        akt = _schluessel(self._aktuell) if self._aktuell else None
        for i, e in enumerate(liste):
            pfad = Path(e["pfad"])
            fehlt = not pfad.is_dir()
            k = QPushButton(self.anzeigename(e).replace("&", "&&"))
            k.setFlat(True)
            k.setCursor(Qt.CursorShape.PointingHandCursor)
            stil(k, self._STIL)
            k.setProperty("aktuell", "true" if akt == _schluessel(pfad) else "false")
            k.setProperty("fehlt", "true" if fehlt else "false")
            k.setToolTip(tr("{pfad}\nOrdner nicht gefunden").format(pfad=pfad) if fehlt else str(pfad))
            k.clicked.connect(lambda _=False, p=pfad: self._geklickt(p))
            k.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            k.customContextMenuRequested.connect(
                lambda pos, p=pfad, b=k: self._knopf_menue(p).exec(b.mapToGlobal(pos))
            )
            self._zeile.insertWidget(i, k)
            self.knoepfe.append(k)
        self.setVisible(bool(liste))

    # --- Aktionen ------------------------------------------------------

    def _geklickt(self, pfad: Path) -> None:
        if pfad.is_dir():
            self.ordner_geoeffnet.emit(pfad)
            return
        antwort = QMessageBox.question(
            self,
            tr("Ordner nicht gefunden"),
            tr("Der Ordner existiert nicht mehr:\n{pfad}\n\nFavorit entfernen?").format(pfad=pfad),
        )
        if antwort == QMessageBox.StandardButton.Yes:
            self.entfernen(pfad)

    def _umbenennen_fragen(self, pfad: Path) -> None:
        i = self._index(pfad)
        if i < 0:
            return
        aktuell = self.anzeigename(self.favoriten()[i])
        name, ok = QInputDialog.getText(
            self, tr("Favorit umbenennen"), tr("Anzeigename (leer = Ordnername):"), text=aktuell
        )
        if ok:
            self.umbenennen(pfad, name)

    def _knopf_menue(self, pfad: Path) -> QMenu:
        """Kontextmenue eines Favoriten-Knopfs (getrennt, damit es testbar ist)."""
        menu = QMenu(self)
        i = self._index(pfad)
        if pfad.is_dir():
            kopier_eintrag(menu, self.auswahl_pruefer, lambda: self.copy_here_requested.emit(pfad))
            menu.addSeparator()
        menu.addAction(tr("Entfernen")).triggered.connect(lambda: self.entfernen(pfad))
        menu.addAction(tr("Umbenennen (Anzeigename)")).triggered.connect(
            lambda: self._umbenennen_fragen(pfad)
        )
        links = menu.addAction(tr("Nach links"))
        links.setEnabled(i > 0)
        links.triggered.connect(lambda: self.verschieben(pfad, -1))
        rechts = menu.addAction(tr("Nach rechts"))
        rechts.setEnabled(0 <= i < len(self.favoriten()) - 1)
        rechts.triggered.connect(lambda: self.verschieben(pfad, 1))
        menu.addSeparator()
        menu.addAction(oeffnen_text()).triggered.connect(lambda: im_dateimanager_zeigen(pfad))
        return menu

    def _leere_flaeche_menue(self, pos) -> None:
        if self._aktuell is None:
            return
        aktuellen_ordner_menue(self, self, self._aktuell).exec(self.mapToGlobal(pos))


def aktuellen_ordner_menue(parent, leiste: FavoritenLeiste, ordner: Path) -> QMenu:
    """Menue "Aktuellen Ordner als Favorit merken" bzw. "Favorit entfernen"."""
    menu = QMenu(parent)
    text = FAVORIT_ENTFERNEN_TEXT if leiste.ist_favorit(ordner) else AKTUELLEN_MERKEN_TEXT
    menu.addAction(text).triggered.connect(lambda: leiste.umschalten(ordner))
    return menu
